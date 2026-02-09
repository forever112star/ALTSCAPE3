import os
import json
import requests
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory

app = Flask(__name__, static_folder='.', static_url_path='')

DATA_FILE = 'data.json'
IMAGE_DIR = 'images'
VIDEO_DIR = 'videos'
INQUIRIES_FILE = 'inquiries.json'

# Ensure directories exist
for d in [IMAGE_DIR, VIDEO_DIR]:
    if not os.path.exists(d):
        os.makedirs(d)


def load_data():
    if not os.path.exists(DATA_FILE):
        return {}
    with open(DATA_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_data(data):
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


def load_inquiries():
    if not os.path.exists(INQUIRIES_FILE):
        return []
    with open(INQUIRIES_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_inquiries(data):
    with open(INQUIRIES_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


def send_telegram(message):
    """Send message to Telegram if configured."""
    data = load_data()
    tg = data.get('telegram', {})
    
    if not tg.get('enabled') or not tg.get('botToken') or not tg.get('chatId'):
        return False
    
    try:
        url = f"https://api.telegram.org/bot{tg['botToken']}/sendMessage"
        resp = requests.post(url, json={
            'chat_id': tg['chatId'],
            'text': message,
            'parse_mode': 'HTML'
        }, timeout=10)
        return resp.json().get('ok', False)
    except Exception as e:
        print(f"Telegram error: {e}")
        return False


# ==================== ROUTES ====================

@app.route('/')
def index():
    return send_from_directory('.', 'index.html')


@app.route('/admin')
def admin():
    return send_from_directory('.', 'admin.html')


@app.route('/api/login', methods=['POST'])
def login():
    req = request.json
    user_id = req.get('id')
    user_pw = req.get('pw')
    
    data = load_data()
    admin_creds = data.get('admin', {"id": "admin", "pw": "1234"})
    
    if user_id == admin_creds['id'] and user_pw == admin_creds['pw']:
        return jsonify({"success": True})
    return jsonify({"success": False, "message": "Invalid credentials"}), 401


@app.route('/api/content', methods=['GET', 'POST'])
def content():
    if request.method == 'GET':
        return jsonify(load_data())
    elif request.method == 'POST':
        new_data = request.json
        current_data = load_data()
        
        # Preserve admin credentials
        if 'admin' not in new_data:
            new_data['admin'] = current_data.get('admin', {"id": "admin", "pw": "1234"})
            
        save_data(new_data)
        return jsonify({"success": True})


@app.route('/api/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({"success": False, "message": "No file part"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"success": False, "message": "No selected file"}), 400
    
    # Determine directory based on file type
    filename = file.filename
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    
    if ext in ['mp4', 'webm', 'mov', 'avi']:
        target_dir = VIDEO_DIR
        path_prefix = 'videos'
    else:
        target_dir = IMAGE_DIR
        path_prefix = 'images'
    
    filepath = os.path.join(target_dir, filename)
    file.save(filepath)
    
    return jsonify({"success": True, "path": f"{path_prefix}/{filename}"})


@app.route('/api/inquiry', methods=['POST'])
def submit_inquiry():
    """Handle contact form submissions."""
    data = request.json
    
    # Validate required fields
    if not data.get('name') or not data.get('email') or not data.get('message'):
        return jsonify({"success": False, "message": "Missing required fields"}), 400
    
    # Add timestamp
    data['timestamp'] = datetime.now().isoformat()
    data['status'] = 'new'
    
    # Save to inquiries file
    inquiries = load_inquiries()
    inquiries.append(data)
    save_inquiries(inquiries)
    
    # Send Telegram notification
    tg_message = f"""
🔔 <b>새 문의가 접수되었습니다!</b>

👤 이름: {data.get('name')}
🏢 회사: {data.get('company', '-')}
📧 이메일: {data.get('email')}
📱 연락처: {data.get('phone', '-')}
🔧 서비스: {data.get('service', '-')}

📝 문의내용:
{data.get('message')}

⏰ {data['timestamp'][:16].replace('T', ' ')}
"""
    send_telegram(tg_message)
    
    return jsonify({"success": True})


@app.route('/api/inquiries', methods=['GET'])
def get_inquiries():
    """Get all inquiries (admin only)."""
    return jsonify(load_inquiries())


if __name__ == '__main__':
    print("=" * 50)
    print("  ALT SCAPE Server")
    print("=" * 50)
    print("  Local:      http://localhost:5000")
    print("  Network:    http://0.0.0.0:5000 (Check IP)")
    print("  Admin:      http://localhost:5000/admin")
    print("=" * 50)
    app.run(host='0.0.0.0', port=5000, debug=True)
