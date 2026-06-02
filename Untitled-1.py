import os
from flask import Flask, render_template_string, request, redirect, url_for, flash, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import PyPDF2
import docx
import re

# --------------------------------------------------------------------------------
# CONFIGURATION
# --------------------------------------------------------------------------------
app = Flask(__name__)
app.config['SECRET_KEY'] = 'supersecretkey'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///legal_analyzer.db'
app.config['UPLOAD_FOLDER'] = 'uploads'

if not os.path.exists('uploads'):
    os.makedirs('uploads')

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# --------------------------------------------------------------------------------
# DATABASE MODELS
# --------------------------------------------------------------------------------
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

class Document(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(250))
    text = db.Column(db.Text)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --------------------------------------------------------------------------------
# SIMPLE AI ANALYZER (CLAUSE + RISK EXTRACTION)
# --------------------------------------------------------------------------------
def extract_text(filepath):
    if filepath.endswith(".pdf"):
        text = ""
        with open(filepath, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                extracted = page.extract_text()
                if extracted:
                    text += extracted
        return text

    elif filepath.endswith(".docx"):
        doc = docx.Document(filepath)
        return "\n".join([paragraph.text for paragraph in doc.paragraphs])

    return ""

def ai_legal_analysis(text):
    clauses = re.findall(r'.{0,50}(Agreement|Termination|Liability|Confidential).*', text, flags=re.IGNORECASE)
    risk_score = len(re.findall(r"liability|penalty|damages", text, re.IGNORECASE))
    return {
        "clauses_found": clauses[:10], 
        "risk_score": risk_score
    }

# --------------------------------------------------------------------------------
# HTML TEMPLATES (INLINE)
# --------------------------------------------------------------------------------
base_html = """
<!DOCTYPE html>
<html>
<head>
<title>AI Legal Analyzer</title>
<style>
body { font-family: Arial; margin: 40px; background:#f4f4f4; }
.card { background:white; padding:20px; border-radius:10px; width:400px; margin:auto; }
a { text-decoration:none; margin:10px; }
button { margin-top:10px; }
</style></head><body>
<div style="text-align:center">
    <h2>AI Powered Legal Document Analyzer</h2>
</div>
<div class="card">
    {% block content %}{% endblock %}
</div>
</body></html>
"""

# --------------------------------------------------------------------------------
# ROUTES
# --------------------------------------------------------------------------------
@app.route('/')
def home():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == "POST":
        username = request.form['username']
        password = generate_password_hash(request.form['password'])
        db.session.add(User(username=username, password=password))
        db.session.commit()
        flash("Registration successful! Please login.")
        return redirect(url_for('login'))
    return render_template_string(base_html + """
{% block content %}
<h3>Register</h3>
<form method="POST">
<input name="username" placeholder="Username" required><br><br>
<input type="password" name="password" placeholder="Password" required><br><br>
<button type="submit">Register</button>
</form><br>
<a href="{{ url_for('login') }}">Login</a>
{% endblock %}
""")

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == "POST":
        user = User.query.filter_by(username=request.form['username']).first()
        if user and check_password_hash(user.password, request.form['password']):
            login_user(user)
            return redirect(url_for('dashboard'))
        flash("Invalid credentials")
    return render_template_string(base_html + """
{% block content %}
<h3>Login</h3>
<form method="POST">
<input name="username" placeholder="Username" required><br><br>
<input type="password" name="password" placeholder="Password" required><br><br>
<button type="submit">Login</button>
</form><br>
<a href="{{ url_for('register') }}">Create account</a>
{% endblock %}
""")

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/dashboard', methods=['GET','POST'])
@login_required
def dashboard():
    if request.method == "POST":
        file = request.files['file']
        path = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(path)

        text = extract_text(path)
        analysis = ai_legal_analysis(text)

        doc = Document(filename=file.filename, text=f"{text}\n\nAnalysis:{analysis}", uploaded_by=current_user.id)
        db.session.add(doc)
        db.session.commit()
        flash("File uploaded & analyzed!")

    docs = Document.query.filter_by(uploaded_by=current_user.id).all()

    return render_template_string(base_html + """
{% block content %}
<h3>Dashboard</h3>
<p>Welcome {{ current_user.username }}!</p>
<form method="POST" enctype="multipart/form-data">
<input type="file" name="file" required><br><br>
<button type="submit">Upload & Analyze</button>
</form><br>
<h4>Documents</h4>
<ul>
{% for d in docs %}
<li><a href="/document/{{d.id}}">{{ d.filename }}</a></li>
{% endfor %}
</ul>
<a href="{{ url_for('logout') }}">Logout</a>
{% endblock %}
""", docs=docs)

@app.route('/document/<int:doc_id>')
@login_required
def document(doc_id):
    doc = Document.query.get(doc_id)
    return render_template_string(base_html + """
{% block content %}
<h3>{{ doc.filename }}</h3>
<pre style="text-align:left; font-size:12px;">{{ doc.text }}</pre>
<a href="{{ url_for('dashboard') }}">Back</a>
{% endblock %}
""", doc=doc)

# --------------------------------------------------------------------------------
# START APP
# --------------------------------------------------------------------------------
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
