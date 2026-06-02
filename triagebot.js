/**
 * triagebot.js — Full-featured Remote Primary Care Triage Bot
 */

const express = require('express');
const bodyParser = require('body-parser');
const session = require('express-session');
const app = express();
const PORT = process.env.PORT || 3000;

// ---------------- Middleware ----------------
app.use(bodyParser.urlencoded({ extended: true }));
app.use(bodyParser.json());
app.use(session({
  secret: 'triage-secret-key',
  resave: false,
  saveUninitialized: true
}));

// ---------------- Demo Users ----------------
const USERS = {
  'user1': 'pass1',       // regular user
  'doctor': 'docpass'     // clinician
};

// ---------------- In-memory chat storage ----------------
const conversations = [];

// ---------------- Rule-based triage ----------------
function triage(text) {
  const t = text.toLowerCase();
  if (t.includes('chest pain') || t.includes('difficulty breathing') || t.includes('severe bleeding')) {
    return { urgency: 'emergency', advice: '⚠️ Emergency! Call 108/911 immediately.' };
  }
  if ((t.includes('fever') && t.includes('days')) || t.includes('sore throat') || t.includes('infection')) {
    return { urgency: 'moderate', advice: 'You may have an infection. Consult clinic/telemedicine within 24 hours.' };
  }
  if (t.includes('headache') || t.includes('fatigue') || t.includes('mild')) {
    return { urgency: 'mild', advice: 'This seems mild. Rest, hydrate, and monitor symptoms.' };
  }
  return { urgency: 'unknown', advice: 'Please describe your symptoms clearly.' };
}

// ---------------- Authentication middleware ----------------
function requireLogin(req, res, next) {
  if (!req.session.user) return res.redirect('/login');
  next();
}

function requireDoctor(req, res, next) {
  if (!req.session.user || req.session.user !== 'doctor') return res.send('Access denied');
  next();
}

// ---------------- Routes ----------------

// Login page
app.get('/login', (req, res) => {
  res.send(`
  <!DOCTYPE html>
  <html>
  <head>
    <meta charset="utf-8">
    <title>Login - Triage Bot</title>
    <style>
      body { font-family: Arial, sans-serif; background:#f0f2f5; display:flex; justify-content:center; align-items:center; height:100vh; margin:0; }
      .login-box { background:white; padding:2em; border-radius:10px; box-shadow:0 0 10px rgba(0,0,0,0.2); width:300px; text-align:center; }
      input { width:90%; padding:0.5em; margin:0.5em 0; border-radius:5px; border:1px solid #ccc; }
      button { width:95%; padding:0.6em; border:none; border-radius:5px; background:#007bff; color:white; font-weight:bold; cursor:pointer; }
      button:hover { background:#0056b3; }
    </style>
  </head>
  <body>
    <div class="login-box">
      <h2>Login</h2>
      <form method="post" action="/login">
        <input type="text" name="username" placeholder="Username" required><br>
        <input type="password" name="password" placeholder="Password" required><br>
        <button type="submit">Login</button>
      </form>
    </div>
  </body>
  </html>
  `);
});

// Login handler
app.post('/login', (req, res) => {
  const { username, password } = req.body;
  if (USERS[username] && USERS[username] === password) {
    req.session.user = username;
    return res.redirect(username === 'doctor' ? '/dashboard' : '/');
  }
  res.send('Invalid login. <a href="/login">Try again</a>');
});

// Logout
app.get('/logout', (req, res) => {
  req.session.destroy(() => res.redirect('/login'));
});

// ---------------- Chat page (user) ----------------
app.get('/', requireLogin, (req, res) => {
  if (req.session.user === 'doctor') return res.redirect('/dashboard');
  res.send(`
  <!DOCTYPE html>
  <html>
  <head>
    <meta charset="utf-8">
    <title>Triage Bot</title>
    <style>
      body { font-family: Arial, sans-serif; margin:0; background:#f0f2f5; display:flex; flex-direction:column; height:100vh; }
      header { background:#007bff; color:white; padding:1em; text-align:center; }
      #chat { flex:1; padding:1em; overflow-y:auto; background:white; margin:1em; border-radius:10px; box-shadow:0 0 5px rgba(0,0,0,0.2); }
      .msg { margin:0.5em 0; padding:0.5em; border-radius:5px; max-width:80%; }
      .user { background:#d1e7ff; align-self:flex-end; }
      .bot { background:#d4edda; align-self:flex-start; }
      footer { display:flex; padding:1em; background:white; box-shadow:0 -2px 5px rgba(0,0,0,0.1); }
      input { flex:1; padding:0.5em; border-radius:5px; border:1px solid #ccc; }
      button { padding:0.5em 1em; margin-left:0.5em; border:none; border-radius:5px; background:#007bff; color:white; cursor:pointer; }
      button:hover { background:#0056b3; }
    </style>
  </head>
  <body>
    <header>
      Remote Primary Care Triage Bot - Logged in as ${req.session.user} | <a href="/logout" style="color:white;">Logout</a>
    </header>
    <div id="chat"></div>
    <footer>
      <input id="input" placeholder="Describe your symptoms">
      <button onclick="send()">Send</button>
    </footer>
    <script>
      const chat = document.getElementById('chat');
      const input = document.getElementById('input');

      function append(text, who){
        const div = document.createElement('div');
        div.className='msg '+who;
        div.textContent=text;
        chat.appendChild(div);
        chat.scrollTop = chat.scrollHeight;
      }

      async function send(){
        const text=input.value.trim();
        if(!text) return;
        append('You: '+text,'user');
        input.value='';
        const res=await fetch('/message',{
          method:'POST',
          headers:{'Content-Type':'application/json'},
          body:JSON.stringify({text})
        });
        const data=await res.json();
        append('Bot: '+data.reply,'bot');
      }

      input.addEventListener('keyup', e=>{if(e.key==='Enter') send();});
    </script>
  </body>
  </html>
  `);
});

// ---------------- Chat API ----------------
app.post('/message', requireLogin, (req, res) => {
  const { text } = req.body;
  if (!text) return res.status(400).send({ error: 'text required' });
  const result = triage(text);
  // Save conversation
  conversations.push({ user: req.session.user, text, triage: result, timestamp: new Date() });
  res.send({ reply: result.advice, urgency: result.urgency });
});

// ---------------- Clinician Dashboard ----------------
app.get('/dashboard', requireDoctor, (req, res) => {
  const rows = conversations.map(c => `<tr>
    <td>${c.timestamp.toLocaleString()}</td>
    <td>${c.user}</td>
    <td>${c.text}</td>
    <td>${c.triage.urgency}</td>
    <td>${c.triage.advice}</td>
  </tr>`).join('');
  
  res.send(`
  <!DOCTYPE html>
  <html>
  <head>
    <meta charset="utf-8">
    <title>Clinician Dashboard</title>
    <style>
      body { font-family: Arial; margin:2em; background:#f0f2f5; }
      h1 { color:#007bff; }
      table { width:100%; border-collapse: collapse; }
      th, td { border:1px solid #ccc; padding:0.5em; text-align:left; }
      th { background:#007bff; color:white; }
      tr:nth-child(even) { background:#f2f2f2; }
      a { text-decoration:none; color:#007bff; }
    </style>
  </head>
  <body>
    <h1>Clinician Dashboard</h1>
    <p>Logged in as doctor | <a href="/logout">Logout</a></p>
    <table>
      <tr><th>Timestamp</th><th>User</th><th>Message</th><th>Urgency</th><th>Bot Advice</th></tr>
      ${rows}
    </table>
  </body>
  </html>
  `);
});

// ---------------- Start server ----------------
app.listen(PORT, () => console.log(`Triage bot running at http://localhost:${PORT}`));
