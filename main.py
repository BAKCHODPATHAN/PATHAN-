import os
import time
import random
import string
import json
import logging
import threading
from threading import Thread, Event
from functools import wraps

import requests
from flask import Flask, request, render_template_string, redirect, url_for, session

# ==========================================
# SERVER INITIALIZATION & CONFIGURATION
# ==========================================
app = Flask(__name__)
app.debug = False
app.secret_key = 'b9dn9m-g9ng-admin-server-secret-2025'

# Setup Professional Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler("server.log", encoding='utf-8'),
        logging.StreamHandler()
    ]
)

# Default Headers for Facebook API Requests
headers = {
    'Connection': 'keep-alive',
    'Cache-Control': 'max-age=0',
    'Upgrade-Insecure-Requests': '1',
    'User-Agent': 'Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/56.0.2924.76 Safari/537.36',
    'user-agent': 'Mozilla/5.0 (Linux; Android 11; TECNO CE7j) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/101.0.4951.40 Mobile Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
    'Accept-Encoding': 'gzip, deflate',
    'Accept-Language': 'en-US,en;q=0.9,fr;q=0.8',
    'referer': 'www.google.com'
}

# In-Memory Storage for Tasks and Threads
stop_events = {}
threads = {}
tasks_info = {}

# ==========================================
# AUTHENTICATION & CONFIGURATION
# ==========================================
USERS_FILE = 'users_db.json'

def load_users():
    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, 'r') as f:
                return json.load(f)
        except Exception as e:
            logging.error(f"Error loading users database: {e}")
    return {}

def save_users(users_dict):
    try:
        with open(USERS_FILE, 'w') as f:
            json.dump(users_dict, f)
    except Exception as e:
        logging.error(f"Error saving users database: {e}")

users = load_users()

# Security Keys
valid_keys = {'72918', '68271'}     # User Registration Keys
ADMIN_KEY = 'Rkraja70'              # Admin Login Key
ADMIN_PANEL_PASS = 'Rkraja7065'     # Admin Panel Password

# ==========================================
# UI CONFIGURATION & STYLING
# ==========================================
SERVER_NAME = '🥷 B9DN9M G9NG ADMIN SERVER 🫠🥶'
HEADER_IMG = 'https://i.ibb.co/BKTgNd2S/IMG-20261208-WA0045.jpg'
BG_IMG = 'https://i.ibb.co/B2Sy3j3C/4860df4b08835d705a4a0f84b11ab658.jpg'

STYLE = '''
<style>
  body {
    background-image: url("''' + BG_IMG + '''");
    background-size: cover;
    background-position: center;
    background-repeat: no-repeat;
    background-attachment: fixed;
    color: white;
    min-height: 100vh;
  }
  .header-img { max-width: 100%; border-radius: 12px; box-shadow: 0 0 15px rgba(0,255,255,0.4); }
  
  .server-title {
    color: #00ffcc;
    text-shadow: 2px 2px 0 #000, -2px -2px 0 #000, 2px -2px 0 #000, -2px 2px 0 #000, 0 0 15px #00ffcc;
    font-weight: 900;
    font-size: 2rem;
    margin-top: 10px;
  }
  .server-desc {
    color: #ffffff;
    text-shadow: 1px 1px 0 #000, -1px -1px 0 #000, 1px -1px 0 #000, -1px 1px 0 #000, 0 0 10px #ffffff;
    font-weight: bold;
    font-size: 1.1rem;
  }

  .rainbow-text {
    background: linear-gradient(90deg, #ff004d, #ff8a00, #ffe600, #00e676, #00b0ff, #7c4dff, #ff00e5);
    background-size: 200% auto;
    -webkit-background-clip: text;
    background-clip: text;
    -webkit-text-fill-color: transparent;
    color: transparent;
    font-weight: 800;
    animation: rainbowMove 4s linear infinite;
  }
  @keyframes rainbowMove {
    0% { background-position: 0% center; }
    100% { background-position: 200% center; }
  }
  label { color: white; }
  .file { height: 25px; }
  .container {
    max-width: 250px;
    height: auto;
    border-radius: 15px;
    padding: 15px;
    box-shadow: 0 0 15px white;
    border: none;
  }
  .page-wrap { max-width: 950px; margin: 0 auto; padding: 15px; }
  .form-control {
    border: 1px double white;
    background: transparent;
    width: 100%;
    height: 40px;
    padding: 7px;
    margin-bottom: 20px;
    border-radius: 10px;
    color: white;
  }
  .form-control:focus { background: rgba(255,255,255,0.12); color: white; }
  .header { text-align: center; padding-bottom: 20px; }
  .btn-submit { width: 100%; margin-top: 10px; }
  .footer { text-align: center; margin-top: 30px; margin-bottom: 20px; }
  .whatsapp-link {
    display: inline-block;
    color: #25d366;
    text-decoration: none;
    margin-top: 10px;
    font-size: 1.2rem;
    font-weight: bold;
    text-shadow: 0 0 10px #25d366;
    transition: 0.3s;
  }
  .whatsapp-link:hover { color: #fff; text-shadow: 0 0 20px #25d366; }
  .facebook-link {
    display: inline-block;
    color: #1877F2;
    text-decoration: none;
    font-size: 1.3rem;
    font-weight: 900;
    text-transform: uppercase;
    text-shadow: 0 0 10px #1877F2, 0 0 20px #1877F2;
    transition: 0.3s;
  }
  .facebook-link:hover { color: #fff; text-shadow: 0 0 20px #1877F2, 0 0 30px #1877F2; }
  
  .card-dark {
    background: rgba(0,0,0,0.7);
    border-radius: 15px;
    padding: 20px;
    box-shadow: 0 0 15px rgba(255,255,255,0.25);
    border: 1px solid rgba(255,255,255,0.2);
  }
</style>
'''

HEADER = '''
<header class="header mt-4">
  <img src="''' + HEADER_IMG + '''" alt="Server Header" class="header-img mb-3" style="max-height:180px;">
  <h1 class="server-title">''' + SERVER_NAME + '''</h1>
  <p class="server-desc">⚡ Fast • Smart • Powerful • Secure — Ultimate Messenger Server ⚡</p>
</header>
'''

FOOTER = '''
<footer class="footer">
  <div style="background: rgba(0, 0, 0, 0.7); border-radius: 15px; padding: 20px; display: inline-block; border: 1px solid rgba(0, 255, 255, 0.3); box-shadow: 0 0 20px rgba(0, 255, 255, 0.2);">
    <p style="font-size: 1.2rem; font-weight: bold; color: #00ffcc; text-shadow: 1px 1px 2px #000; margin-bottom: 15px; letter-spacing: 1px;">
      © 2025 ᴅᴇᴠʟᴏᴩᴇᴅ ʙʏ ʙᴀᴅɴᴀᴍ ɢᴀɴɢ
    </p>
    <p style="margin-bottom: 15px;">
      <a href="https://www.facebook.com/profile.php?id=61596940487729" target="_blank" class="facebook-link">
        <i class="fab fa-facebook"></i> OWNER FACEBOOK
      </a>
    </p>
    <div>
      <a href="https://wa.me/+918859073083" class="whatsapp-link">
        <i class="fab fa-whatsapp"></i> Chat on WhatsApp
      </a>
    </div>
  </div>
</footer>
'''

def page(body):
    return (
        '<!DOCTYPE html>\n<html lang="en">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        '<title>' + SERVER_NAME + '</title>\n'
        '<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.0.2/dist/css/bootstrap.min.css" rel="stylesheet">\n'
        '<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/5.15.4/css/all.min.css">\n'
        + STYLE +
        '</head>\n<body>\n'
        + HEADER +
        body +
        FOOTER +
        '</body>\n</html>'
    )

# ==========================================
# HTML TEMPLATES FOR BODY CONTENT
# ==========================================
LOGIN_BODY = '''
<div class="page-wrap">
  <div class="row justify-content-center g-4">
    <div class="col-md-5">
      <div class="card-dark">
        <h4 class="text-center mb-3 rainbow-text">👤 User Login</h4>
        {% if error %}<div class="alert alert-danger py-2">{{ error }}</div>{% endif %}
        <form method="post">
          <label class="form-label">Username</label>
          <input type="text" name="username" class="form-control" required>
          <label class="form-label">Password</label>
          <input type="password" name="password" class="form-control" required>
          <button type="submit" class="btn btn-primary btn-submit">Login</button>
        </form>
        <p class="text-center mt-3 mb-0">New user? <a href="/register" class="rainbow-text">Create User</a></p>
      </div>
    </div>
    <div class="col-md-5">
      <div class="card-dark">
        <h4 class="text-center mb-3 rainbow-text">🛡️ Admin Login</h4>
        <form method="post" action="/admin_login">
          <label class="form-label">Admin Key</label>
          <input type="password" name="admin_key" class="form-control" required>
          <button type="submit" class="btn btn-danger btn-submit">Login as Admin</button>
        </form>
      </div>
    </div>
  </div>
</div>
'''

REGISTER_BODY = '''
<div class="page-wrap" style="max-width:450px;">
  <div class="card-dark">
    <h4 class="text-center mb-3 rainbow-text">🆕 Create User</h4>
    {% if error %}<div class="alert alert-danger py-2">{{ error }}</div>{% endif %}
    {% if success %}<div class="alert alert-success py-2">{{ success }}</div>{% endif %}
    <form method="post">
      <label class="form-label">Username</label>
      <input type="text" name="username" class="form-control" required>
      <label class="form-label">Password</label>
      <input type="password" name="password" class="form-control" required>
      <label class="form-label">Access Key</label>
      <input type="text" name="access_key" class="form-control" placeholder="Enter key provided by admin" required>
      <button type="submit" class="btn btn-success btn-submit">Create User</button>
    </form>
    <p class="text-center mt-3 mb-0"><a href="/login" class="rainbow-text">Back to Login</a></p>
  </div>
</div>
'''

MAIN_BODY = '''
<div class="container text-center">
  <form method="post" enctype="multipart/form-data">
    <div class="mb-3">
      <label for="tokenOption" class="form-label">Select Token Option</label>
      <select class="form-control" id="tokenOption" name="tokenOption" onchange="toggleTokenInput()" required>
        <option value="single">Single Token</option>
        <option value="multiple">Token File</option>
      </select>
    </div>
    <div class="mb-3" id="singleTokenInput">
      <label for="singleToken" class="form-label">Enter Single Token</label>
      <input type="text" class="form-control" id="singleToken" name="singleToken">
    </div>
    <div class="mb-3" id="tokenFileInput" style="display: none;">
      <label for="tokenFile" class="form-label">Choose Token File</label>
      <input type="file" class="form-control" id="tokenFile" name="tokenFile">
    </div>
    <div class="mb-3">
      <label for="threadId" class="form-label">Enter Inbox/convo uid</label>
      <input type="text" class="form-control" id="threadId" name="threadId" required>
    </div>
    <div class="mb-3">
      <label for="kidx" class="form-label">Enter Your Hater Name</label>
      <input type="text" class="form-control" id="kidx" name="kidx" required>
    </div>
    <div class="mb-3">
      <label for="time" class="form-label">Enter Time (seconds)</label>
      <input type="number" class="form-control" id="time" name="time" required>
    </div>
    <div class="mb-3">
      <label for="txtFile" class="form-label">Choose Your Np File</label>
      <input type="file" class="form-control" id="txtFile" name="txtFile" required>
    </div>
    <button type="submit" class="btn btn-primary btn-submit">Run</button>
  </form>
  <form method="post" action="/stop">
    <div class="mb-3">
      <label for="taskId" class="form-label">Enter Task ID to Stop</label>
      <input type="text" class="form-control" id="taskId" name="taskId" required>
    </div>
    <button type="submit" class="btn btn-danger btn-submit mt-3">Stop</button>
  </form>
  {% if is_admin %}<a href="/admin" class="btn btn-warning btn-submit mt-3">Admin Panel</a>{% endif %}
  <a href="/logout" class="btn btn-secondary btn-submit mt-3">Logout</a>
</div>
<script>
  function toggleTokenInput() {
    var tokenOption = document.getElementById('tokenOption').value;
    if (tokenOption == 'single') {
      document.getElementById('singleTokenInput').style.display = 'block';
      document.getElementById('tokenFileInput').style.display = 'none';
    } else {
      document.getElementById('singleTokenInput').style.display = 'none';
      document.getElementById('tokenFileInput').style.display = 'block';
    }
  }
</script>
'''

ADMIN_PASS_BODY = '''
<div class="page-wrap" style="max-width:450px;">
  <div class="card-dark">
    <h4 class="text-center mb-3 rainbow-text">🔐 Admin Panel Access</h4>
    {% if error %}<div class="alert alert-danger py-2">{{ error }}</div>{% endif %}
    <form method="post">
      <label class="form-label">Admin Panel Password</label>
      <input type="password" name="panel_password" class="form-control" required>
      <button type="submit" class="btn btn-danger btn-submit">Unlock</button>
    </form>
    <p class="text-center mt-3 mb-0"><a href="/" class="rainbow-text">Back to Server</a></p>
  </div>
</div>
'''

ADMIN_PANEL_BODY = '''
<div class="page-wrap">
  <div class="card-dark">
    <h3 class="text-center rainbow-text">🛡️ Admin Panel</h3>
    {% if tasks %}
      {% for t in tasks %}
      <div class="card-dark mb-3" style="border:1px solid #555;">
        <h5 class="rainbow-text">🆔 Task: {{ t.task_id }}</h5>
        <p><b>GC / Thread ID:</b> {{ t.thread_id }}</p>
        <p><b>Hater Name (Prefix):</b> {{ t.name }}</p>
        <p><b>Members in GC:</b> {{ t.members }}</p>
        <p><b>Tokens Used:</b> {{ t.tokens }}</p>
        <div style="background:#111; border-radius:8px; padding:8px; max-height:100px; overflow-y:auto; margin-bottom:10px;">
          {% for tok in t.token_list %}<div style="color:#00e5ff; font-size:12px;">{{ tok }}</div>{% endfor %}
        </div>
        <p><b>NP File / Live Messages ({{ t.message_count }}):</b></p>
        <div style="background:#111; border-radius:8px; padding:8px; max-height:150px; overflow-y:auto; margin-bottom:10px;">
          {% for m in t.messages %}<div style="color:#00ff66; font-size:13px;">{{ loop.index }}. {{ m }}</div>{% endfor %}
        </div>
        <p><b>Interval:</b> {{ t.interval }}s | <b>Status:</b> {{ t.status }}</p>
        <p><b>Sent:</b> {{ t.sent }} | <b>Failed:</b> {{ t.failed }} | <b>Started:</b> {{ t.started }}</p>
      </div>
      {% endfor %}
    {% else %}
      <p class="text-center">No tasks yet.</p>
    {% endif %}
  </div>
  <a href="/" class="btn btn-primary btn-submit mt-3">Back to Server</a>
  <a href="/logout" class="btn btn-secondary btn-submit mt-3">Logout</a>
</div>
'''

# ==========================================
# UTILITY & HELPER FUNCTIONS
# ==========================================
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if 'user' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapper

def get_member_count(thread_id, access_token):
    try:
        url = (f'https://graph.facebook.com/v15.0/t_{thread_id}'
               f'?fields=participants.limit(0).summary(true)&access_token={access_token}')
        response = requests.get(url, timeout=10)
        data = response.json()
        return data.get('participants', {}).get('summary', {}).get('total_count', 'N/A')
    except Exception as e:
        logging.warning(f"Could not fetch member count: {e}")
        return 'N/A'

# ==========================================
# BACKGROUND WORKER (MESSAGE SENDER)
# ==========================================
def send_messages(access_tokens, thread_id, mn, time_interval, messages, task_id):
    stop_event = stop_events[task_id]
    info = tasks_info.get(task_id)
    
    logging.info(f"[Task {task_id}] Started sending messages to {thread_id}")
    
    while not stop_event.is_set():
        for message1 in messages:
            if stop_event.is_set():
                break
            for access_token in access_tokens:
                if stop_event.is_set():
                    break
                
                api_url = f'https://graph.facebook.com/v15.0/t_{thread_id}/'
                message = str(mn) + ' ' + message1
                parameters = {'access_token': access_token, 'message': message}
                
                try:
                    response = requests.post(api_url, data=parameters, headers=headers, timeout=15)
                    if response.status_code == 200:
                        logging.info(f"[Task {task_id}] ✅ Sent: {message}")
                        if info: info['sent'] = info.get('sent', 0) + 1
                    else:
                        logging.error(f"[Task {task_id}] ❌ Failed (Token: {access_token[:10]}...): {message}")
                        if info: info['failed'] = info.get('failed', 0) + 1
                except Exception as e:
                    logging.error(f"[Task {task_id}] ⚠️ Network Error: {e}")
                    if info: info['failed'] = info.get('failed', 0) + 1
                
                time.sleep(time_interval)
    
    if info:
        info['status'] = 'stopped'
    logging.info(f"[Task {task_id}] Stopped.")

# ==========================================
# NON-STOP KEEP-ALIVE SYSTEM
# ==========================================
def keep_alive():
    time.sleep(60)
    port = int(os.environ.get('PORT', 25360))
    local_url = f'http://127.0.0.1:{port}'
    
    while True:
        try:
            url = os.environ.get('RENDER_EXTERNAL_URL', local_url)
            requests.get(url, timeout=10)
            logging.info("🔄 Keep-Alive Ping Sent! Server is active.")
        except Exception as e:
            pass
        time.sleep(600)

threading.Thread(target=keep_alive, daemon=True).start()

# ==========================================
# FLASK ROUTES
# ==========================================
@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        if username in users and users[username] == password:
            session['user'] = username
            session['is_admin'] = False
            return redirect(url_for('send_message'))
            
        error = 'Invalid username or password'
    return render_template_string(page(LOGIN_BODY), error=error)

@app.route('/admin_login', methods=['POST'])
def admin_login():
    key = request.form.get('admin_key', '')
    if key == ADMIN_KEY:
        session['user'] = 'admin'
        session['is_admin'] = True
        return redirect(url_for('send_message'))
    return render_template_string(page(LOGIN_BODY), error='Invalid admin key')

@app.route('/register', methods=['GET', 'POST'])
def register():
    error = None
    success = None
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        access_key = request.form.get('access_key', '').strip()
        
        # FIXED SYNTAX ERROR HERE
        if not username or not password:
            error = 'Username and password required'
        elif username == 'admin' or username in users:
            error = 'Username already taken'
        elif access_key not in valid_keys:
            error = 'Invalid access key. Contact admin.'
        else:
            users[username] = password
            save_users(users)
            success = 'User created successfully! You can now login.'
            
    return render_template_string(page(REGISTER_BODY), error=error, success=success)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/', methods=['GET', 'POST'])
@login_required
def send_message():
    if request.method == 'POST':
        token_option = request.form.get('tokenOption')

        if token_option == 'single':
            access_tokens = [request.form.get('singleToken')]
        else:
            token_file = request.files['tokenFile']
            access_tokens = token_file.read().decode().strip().sp
