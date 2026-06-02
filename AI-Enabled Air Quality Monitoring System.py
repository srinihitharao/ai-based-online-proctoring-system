AI-Enabled Air Quality Monitoring System
Single-file Flask application with:
- User registration & login (Flask-Login + SQLite)
- Real-time monitoring via Flask-SocketIO
- Dashboard with live Chart.js graph
- Alerts and in-app messages when AQI thresholds exceeded
- Simple AI model (scikit-learn) that predicts next AQI value from recent readings

Dependencies:
pip install flask flask_sqlalchemy flask_login flask_socketio eventlet sklearn joblib

Run:
python AI_Air_Quality_Monitoring_Flask_App.py
Open http://127.0.0.1:5000/

NOTE: This is a self-contained demo. In production, separate templates/static, secure secrets, use HTTPS, use proper message/email delivery, hardware sensor integration, and robust model training.
"""

from flask import Flask, render_template_string, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_socketio import SocketIO, emit
from werkzeug.security import generate_password_hash, check_password_hash
from threading import Thread, Event
import time, random, datetime
import numpy as np
from sklearn.linear_model import LinearRegression
import joblib
import os

# ----------------------
# Config
# ----------------------
app = Flask(__name__)
app.config['SECRET_KEY'] = 'replace-this-with-a-secure-random-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///aq_monitor.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
socketio = SocketIO(app, cors_allowed_origins='*')

# ----------------------
# Database models
# ----------------------
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Reading(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    pm25 = db.Column(db.Float)
    pm10 = db.Column(db.Float)
    aqi = db.Column(db.Float)

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)
    content = db.Column(db.String(1000))
    level = db.Column(db.String(20))  # info, warning, critical

# ----------------------
# Login manager
# ----------------------
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ----------------------
# Simple AI model: predict next AQI from last N aqi values
# We'll train a quick linear regression on synthetic data at startup
# ----------------------
MODEL_PATH = 'aqi_model.joblib'
WINDOW = 5

def train_dummy_model():
    # synthetic dataset: sequences -> next value
    X = []
    y = []
    for _ in range(2000):
        base = random.uniform(20, 120)
        trend = random.uniform(-2, 2)
        seq = [base + i*trend + random.gauss(0,5) for i in range(WINDOW)]
        nxt = seq[-1] + trend + random.gauss(0,5)
        X.append(seq)
        y.append(nxt)
    X = np.array(X)
    y = np.array(y)
    model = LinearRegression()
    model.fit(X, y)
    joblib.dump(model, MODEL_PATH)
    return model

if os.path.exists(MODEL_PATH):
    model = joblib.load(MODEL_PATH)
else:
    model = train_dummy_model()

# ----------------------
# Sensor simulator (in background thread)
# Replace this with real sensor reading code when integrating with hardware
# Emits 'new_reading' events via SocketIO
# ----------------------
thread = None
thread_stop_event = Event()

def compute_aqi(pm25, pm10):
    # VERY simplified combined index — for demo only
    # Real AQI calculation is more involved.
    aqi = 0.5*(pm25/12.0*50) + 0.5*(pm10/50.0*50)
    return round(aqi, 2)

def sensor_thread():
    recent = [50]*WINDOW
    while not thread_stop_event.is_set():
        # simulate small random walk on pm2.5 and pm10
        pm25 = max(0, recent[-1] + random.gauss(0,3))
        pm10 = max(0, pm25 + random.gauss(0,5))
        aqi = compute_aqi(pm25, pm10)
        r = Reading(pm25=pm25, pm10=pm10, aqi=aqi)
        db.session.add(r)
        db.session.commit()

        # store in local window for model
        recent.append(aqi)
        recent = recent[-WINDOW:]

        # AI prediction
        pred = None
        try:
            arr = np.array(recent[-WINDOW:]).reshape(1, -1)
            pred = float(model.predict(arr)[0])
            pred = round(pred,2)
        except Exception as e:
            pred = None

        payload = {
            'timestamp': r.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            'pm25': round(pm25,2),
            'pm10': round(pm10,2),
            'aqi': aqi,
            'predicted_aqi': pred
        }
        socketio.emit('new_reading', payload)

        # Alerts / messages
        if aqi > 150:
            msg = Message(content=f'Critical AQI detected: {aqi}', level='critical')
            db.session.add(msg)
            db.session.commit()
            socketio.emit('alert', {'content': msg.content, 'level': msg.level})
        elif aqi > 100:
            msg = Message(content=f'High AQI detected: {aqi}', level='warning')
            db.session.add(msg)
            db.session.commit()
            socketio.emit('alert', {'content': msg.content, 'level': msg.level})

        time.sleep(3)

# ----------------------
# Routes + Templates (render_template_string to keep single-file)
# ----------------------

BASE_HTML = '''
<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <title>AI Air Quality Monitor</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.5.4/socket.io.min.js"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/milligram/1.4.1/milligram.min.css">
  <style>
    body{padding:20px}
    .chart-container{width:100%;height:300px}
    .alert{padding:10px;margin:10px 0}
    .critical{background:#ffcccc}
    .warning{background:#fff0b3}
  </style>
</head>
<body>
  <header>
    <h3>AI Air Quality Monitoring</h3>
    <nav>
      {% if current_user.is_authenticated %}
        Logged in as {{ current_user.username }} | <a href="{{ url_for('logout') }}">Logout</a>
      {% else %}
        <a href="{{ url_for('login') }}">Login</a> | <a href="{{ url_for('register') }}">Register</a>
      {% endif %}
    </nav>
    <hr>
  </header>
  <main>
    {% block body %}{% endblock %}
  </main>
</body>
</html>
'''

INDEX_HTML = '''
{% extends 'base' %}
{% block body %}
<div style="display:flex;gap:20px;align-items:flex-start;">
  <div style="flex:2">
    <h4>Live AQI</h4>
    <div class="chart-container">
      <canvas id="aqiChart"></canvas>
    </div>
    <h4>Latest Reading</h4>
    <ul id="latest">
      <li>--</li>
    </ul>
  </div>
  <div style="flex:1">
    <h4>Alerts & Messages</h4>
    <div id="alerts"></div>
    <h4>Send Message</h4>
    <form id="msgForm">
      <textarea id="msgText" rows="3" style="width:100%"></textarea>
      <button type="submit">Send</button>
    </form>
  </div>
</div>
<script>
const socket = io();
let labels = [];
let data = [];
const MAX_POINTS = 30;
const ctx = document.getElementById('aqiChart').getContext('2d');
const aqiChart = new Chart(ctx, {
  type: 'line',
  data: {
    labels: labels,
    datasets: [{ label: 'AQI', data: data, tension:0.2, fill:false }]
  },
  options: { scales: { x: { display:true }, y: { beginAtZero:true } } }
});

socket.on('connect', () => console.log('connected'));
socket.on('new_reading', payload => {
  const ts = payload.timestamp;
  labels.push(ts);
  data.push(payload.aqi);
  if (labels.length>MAX_POINTS){ labels.shift(); data.shift(); }
  aqiChart.update();
  document.getElementById('latest').innerHTML = `
    <li>Time: ${ts}</li>
    <li>PM2.5: ${payload.pm25}</li>
    <li>PM10: ${payload.pm10}</li>
    <li>AQI: ${payload.aqi}</li>
    <li>AI Predicted next AQI: ${payload.predicted_aqi}</li>
  `;
});

socket.on('alert', a => {
  const d = document.createElement('div');
  d.className = 'alert ' + a.level;
  d.textContent = `[${a.level.toUpperCase()}] ` + a.content;
  document.getElementById('alerts').prepend(d);
});

// load historical data
fetch('/history').then(r=>r.json()).then(j=>{
  j.forEach(item => { labels.push(item.timestamp); data.push(item.aqi); });
  aqiChart.update();
});

// sending messages
const msgForm = document.getElementById('msgForm');
msgForm.addEventListener('submit', e=>{
  e.preventDefault();
  const text = document.getElementById('msgText').value.trim();
  if(!text) return;
  fetch('/send_message', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({content:text})})
    .then(r=>r.json()).then(j=>{ document.getElementById('msgText').value=''; });
});
</script>
{% endblock %}
'''

LOGIN_HTML = '''
{% extends 'base' %}
{% block body %}
<h4>Login</h4>
<form method="POST">
  <label>Username
    <input name="username" required>
  </label>
  <label>Password
    <input type="password" name="password" required>
  </label>
  <button type="submit">Login</button>
</form>
{% endblock %}
'''

REGISTER_HTML = '''
{% extends 'base' %}
{% block body %}
<h4>Register</h4>
<form method="POST">
  <label>Username
    <input name="username" required>
  </label>
  <label>Password
    <input type="password" name="password" required>
  </label>
  <button type="submit">Register</button>
</form>
{% endblock %}
'''

# Flask template loader replacement for render_template_string extends
@app.context_processor
def inject_templates():
    return dict()

@app.route('/')
@login_required
def index():
    return render_template_string('{% include "index" %}', current_user=current_user)

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('index'))
        else:
            flash('Invalid credentials', 'error')
    return render_template_string('{% include "login" %}')

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if User.query.filter_by(username=username).first():
            flash('Username exists', 'error')
        else:
            u = User(username=username)
            u.set_password(password)
            db.session.add(u)
            db.session.commit()
            flash('Registered. Please login.', 'success')
            return redirect(url_for('login'))
    return render_template_string('{% include "register" %}')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/history')
@login_required
def history():
    rows = Reading.query.order_by(Reading.timestamp.desc()).limit(30).all()
    out = []
    for r in reversed(rows):
        out.append({'timestamp': r.timestamp.strftime('%Y-%m-%d %H:%M:%S'), 'aqi': r.aqi})
    return jsonify(out)

@app.route('/send_message', methods=['POST'])
@login_required
def send_message():
    data = request.get_json() or {}
    content = data.get('content','').strip()
    if content:
        m = Message(content=f'{current_user.username}: {content}', level='info')
        db.session.add(m)
        db.session.commit()
        socketio.emit('alert', {'content': m.content, 'level': m.level})
        return jsonify({'status':'ok'})
    return jsonify({'status':'error','reason':'empty'})

# Register the template strings with a tiny loader
from jinja2 import DictLoader
app.jinja_loader = DictLoader({
    'base': BASE_HTML,
    'index': INDEX_HTML,
    'login': LOGIN_HTML,
    'register': REGISTER_HTML
})

# ----------------------
# SocketIO event handlers (if needed)
# ----------------------
@socketio.on('connect')
def handle_connect():
    print('client connected')

# ----------------------
# Setup DB and background thread
# ----------------------

def setup_app():
    db.create_all()
    # create an admin user if none
    if not User.query.filter_by(username='admin').first():
        admin = User(username='admin')
        admin.set_password('admin')
        db.session.add(admin)
        db.session.commit()

    global thread
    if thread is None:
        thread = Thread(target=sensor_thread)
        thread.daemon = True
        thread.start()

# ----------------------
# Main
# ----------------------
if __name__ == '__main__':
    setup_app()
    # Note: eventlet recommended for production with SocketIO
    socketio.run(app, host='0.0.0.0', port=5000)
