"""
app.py  —  Birthday App Backend  v2.1
Flask server with Admin panel + Profile/Share page support.

NEW in v2.1:
  GET  /profile   → public profile & shareable link generator page
"""

from flask import Flask, jsonify, request, send_from_directory, session
from flask_cors import CORS
from datetime import datetime
from functools import wraps
from werkzeug.utils import secure_filename
import json, os, uuid

BASE_DIR     = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
FRONTEND_DIR = os.path.join(PROJECT_ROOT, "frontend")

def resolve_path(filename):
    p1 = os.path.join(PROJECT_ROOT, filename)
    if os.path.exists(p1):
        return p1
    return os.path.join(BASE_DIR, filename)

CONFIG_FILE    = resolve_path("config.json")
WISHES_FILE    = resolve_path("wishes.json")
REACTIONS_FILE = resolve_path("reactions.json")

UPLOADS_DIR    = os.path.join(PROJECT_ROOT, "uploads") if os.path.exists(os.path.join(PROJECT_ROOT, "uploads")) else os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOADS_DIR, exist_ok=True)

import re
from pymongo import MongoClient
try:
    from dotenv import load_dotenv
    env_path = resolve_path(".env")
    if os.path.exists(env_path):
        load_dotenv(env_path)
    else:
        load_dotenv(os.path.join(BASE_DIR, ".env"))
except Exception:
    pass

MONGODB_URI = os.getenv(
    "MONGODB_URI",
    "mongodb+srv://dkai1111zin_db_user:k8PIPAx1nx2zjRb4@cluster0.di8m008.mongodb.net/?retryWrites=true&w=majority"
)

mongo_client = None
db = None

try:
    mongo_client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=4000)
    mongo_client.admin.command('ping')
    db = mongo_client["happy_birthday_db"]
    print("[*] MongoDB Atlas Connected Successfully!")
except Exception as e:
    print(f"[!] MongoDB Atlas Connection Warning (using local JSON fallback)")
    db = None

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "bday-secret-xk9q-2024")

# Enable CORS for localhost, Vercel deployments, and custom FRONTEND_URL
CORS(app, supports_credentials=True, origins=[
    "http://localhost:5000",
    "http://127.0.0.1:5000",
    "http://localhost:3000",
    re.compile(r"https://.*\.vercel\.app"),
    os.getenv("FRONTEND_URL", "*")
])

if os.getenv("RENDER") or os.getenv("FLASK_ENV") == "production":
    app.config["SESSION_COOKIE_SAMESITE"] = "None"
    app.config["SESSION_COOKIE_SECURE"] = True

ALLOWED_EXT    = {"png", "jpg", "jpeg", "gif", "webp"}
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin")

def load_json(path, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_stored_config():
    if db is not None:
        try:
            doc = db.app_config.find_one({"_id": "main_config"})
            if doc:
                doc.pop("_id", None)
                return doc
            else:
                local_cfg = load_json(CONFIG_FILE, DEFAULT_CONFIG)
                db.app_config.replace_one({"_id": "main_config"}, local_cfg, upsert=True)
                return local_cfg
        except Exception as e:
            print(f"[!] MongoDB config load error: {e}")
    return load_json(CONFIG_FILE, DEFAULT_CONFIG)

def persist_config(cfg_data):
    save_json(CONFIG_FILE, cfg_data)
    if db is not None:
        try:
            db.app_config.replace_one({"_id": "main_config"}, cfg_data, upsert=True)
        except Exception as e:
            print(f"[!] MongoDB config save error: {e}")

def load_stored_wishes():
    if db is not None:
        try:
            return list(db.wishes.find({}, {"_id": 0}))
        except Exception as e:
            print(f"[!] MongoDB wishes load error: {e}")
    return load_json(WISHES_FILE, [])

def persist_wish(wish_item):
    wishes_list = load_json(WISHES_FILE, [])
    wishes_list.append(wish_item)
    save_json(WISHES_FILE, wishes_list)
    if db is not None:
        try:
            db.wishes.insert_one(dict(wish_item))
        except Exception as e:
            print(f"[!] MongoDB wish insert error: {e}")

def remove_stored_wish(wish_id):
    wishes_list = load_json(WISHES_FILE, [])
    before = len(wishes_list)
    wishes_list = [w for w in wishes_list if w.get("id") != wish_id]
    save_json(WISHES_FILE, wishes_list)
    if db is not None:
        try:
            db.wishes.delete_one({"id": wish_id})
        except Exception as e:
            print(f"[!] MongoDB wish delete error: {e}")
    return len(wishes_list) < before

def reset_stored_wishes():
    save_json(WISHES_FILE, [])
    if db is not None:
        try:
            db.wishes.delete_many({})
        except Exception as e:
            print(f"[!] MongoDB clear wishes error: {e}")

def load_stored_reactions():
    if db is not None:
        try:
            doc = db.reactions.find_one({"_id": "main_reactions"})
            if doc:
                doc.pop("_id", None)
                return doc
        except Exception as e:
            print(f"[!] MongoDB reactions load error: {e}")
    return load_json(REACTIONS_FILE, {})

def persist_reactions(reactions_data):
    save_json(REACTIONS_FILE, reactions_data)
    if db is not None:
        try:
            db.reactions.replace_one({"_id": "main_reactions"}, reactions_data, upsert=True)
        except Exception as e:
            print(f"[!] MongoDB reactions save error: {e}")

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXT

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("admin_logged_in"):
            return jsonify({"status": "error", "message": "Unauthorized — please login"}), 401
        return f(*args, **kwargs)
    return decorated

DEFAULT_CONFIG = {
    "name": "Candy", "date": "30 April", "year": 2003,
    "tagline": "Every moment with you is a treasure ♡",
    "messages": {
        "english": (
            "You are not just a friend — you are my safe place, "
            "my biggest support, and my favorite person. "
            "Thank you for all the laughs, secrets, and memories we share. "
            "May all your dreams come true, and may our friendship last forever 🌙"
        ),
        "indonesian": (
            "Selamat ulang tahun, sayang. Hari ini adalah harimu — "
            "hari yang membuat dunia ini menjadi tempat yang jauh lebih indah. "
            "Semoga usiamu yang baru ini membawa kebahagiaan yang tak terbatas."
        ),
        "finale": "May every dream you hold become the life you live.<br/>You are so deeply loved — today and always. 💗",
    },
    "images": [
        "https://i.pinimg.com/736x/0f/86/82/0f8682ae3227fe1ac08660d37698c986.jpg",
        "https://i.pinimg.com/1200x/f5/b6/60/f5b660c6e56895c750b2150b78a518a2.jpg",
        "https://i.pinimg.com/736x/5b/9c/62/5b9c6206363712e227ba01749dfd0d5a.jpg",
        "https://i.pinimg.com/736x/02/4a/12/024a1262af19b75161ed997e413a4333.jpg",
        "https://i.pinimg.com/736x/50/dd/98/50dd9845d32d3f3ab08e56d5099253f2.jpg",
        "https://i.pinimg.com/736x/30/38/12/303812cabfce80fdf4bf7b530aa4b70f.jpg",
        "https://i.pinimg.com/736x/ab/7b/18/ab7b18819fcfc853a3a6b5b14b39ae12.jpg",
        "https://i.pinimg.com/736x/11/01/1f/11011f41aaa5f00aaf999b117d450593.jpg",
        "https://i.pinimg.com/736x/83/f4/8b/83f48bc19ae41e68ea69ac909ee2c0ca.jpg",
        "https://i.pinimg.com/736x/d5/52/35/d55235a106f1dc49902cef739c3bb810.jpg",
        "https://i.pinimg.com/736x/ef/13/5b/ef135b75d17c3b55abccf241e06df349.jpg",
        "https://i.pinimg.com/736x/71/a3/d3/71a3d3d8019cd36efd037025f6356a9b.jpg",
        "https://i.pinimg.com/736x/36/4a/29/364a29bdaf21a32b207cff193478948b.jpg",
    ],
    "gallery": [
        {"index": 1, "caption": "Golden moments",  "big": True,  "icon": "🌹"},
        {"index": 0, "caption": "Sweet Moments",     "big": False, "icon": "🌸"},
        {"index": 2, "caption": "Celebrate life",   "big": False, "icon": "🎉"},
        {"index": 5, "caption": "Joy & laughter",   "big": False, "icon": "✨"},
        {"index": 6, "caption": "Party vibes",      "big": False, "icon": "🎊"},
    ],
    "polaroids": [
        {"index": 9,  "caption": "Best friends forever 💕"},
        {"index": 10, "caption": "Adventures together 🌟"},
        {"index": 11, "caption": "Laughing all day 😂"},
        {"index": 12, "caption": "Our secret place 🌸"},
        {"index": 7,  "caption": "Dream big 🌟"},
        {"index": 3,  "caption": "Sweet moments 🍰"},
        {"index": 4,  "caption": "Together always 💗"},
        {"index": 8,  "caption": "Beautiful soul 💜"},
    ],
    "sequence": [
        {"id": "s0", "duration": 4500, "label": "Opening"},
        {"id": "s1", "duration": 5000, "label": "Title"},
        {"id": "s2", "duration": 7500, "label": "Birthday Card"},
        {"id": "s3", "duration": 7000, "label": "Letter"},
        {"id": "s4", "duration": 5500, "label": "Gallery"},
        {"id": "s5", "duration": 8000, "label": "Memories"},
        {"id": "s6", "duration": 5500, "label": "Celebrate ✨"},
        {"id": "s7", "duration": 9000, "label": "Finale 💗"},
    ],
    "scene_photos": {"s2": 3, "s3": 4, "s7": 8},
}

config    = load_stored_config()
wishes    = load_stored_wishes()
reactions = load_stored_reactions()

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PUBLIC ROUTES
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@app.route("/")
def index():
    if os.path.exists(os.path.join(FRONTEND_DIR, "index.html")):
        return send_from_directory(FRONTEND_DIR, "index.html")
    return jsonify({"status": "ok", "message": "Birthday App Backend API v2.1 is running 🚀"})

@app.route("/admin")
def admin_page():
    if os.path.exists(os.path.join(FRONTEND_DIR, "admin.html")):
        return send_from_directory(FRONTEND_DIR, "admin.html")
    return jsonify({"status": "ok", "message": "Admin API Backend service is running"})

@app.route("/profile")
def profile_page():
    if os.path.exists(os.path.join(FRONTEND_DIR, "profile.html")):
        return send_from_directory(FRONTEND_DIR, "profile.html")
    return jsonify({"status": "ok", "message": "Profile API Backend service is running"})

@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(UPLOADS_DIR, filename)

@app.route("/api/config")
def get_config():
    global config
    config = load_stored_config()
    return jsonify({"status": "ok", "data": config})

MONTH_MAP = {
    'january': 1, 'jan': 1, 'february': 2, 'feb': 2, 'march': 3, 'mar': 3,
    'april': 4, 'apr': 4, 'may': 5, 'june': 6, 'jun': 6, 'july': 7, 'jul': 7,
    'august': 8, 'aug': 8, 'september': 9, 'sep': 9, 'sept': 9,
    'october': 10, 'oct': 10, 'november': 11, 'nov': 11, 'december': 12, 'dec': 12
}

def parse_birthday_date(date_str):
    import re
    if not date_str:
        return 4, 30
    parts = re.findall(r'[A-Za-z]+|\d+', str(date_str))
    day, month = 30, 4
    for p in parts:
        if p.isdigit():
            day = int(p)
        elif p.lower() in MONTH_MAP:
            month = MONTH_MAP[p.lower()]
    return month, day

@app.route("/api/countdown")
def countdown():
    cfg = load_stored_config()
    name = cfg.get("name", "Birthday Person")
    date_str = cfg.get("date", "30 April")
    month, day = parse_birthday_date(date_str)
    
    now = datetime.now()
    try:
        target = datetime(now.year, month, day)
    except ValueError:
        target = datetime(now.year, 4, 30)

    if now > target and not (now.month == month and now.day == day):
        try:
            target = datetime(now.year + 1, month, day)
        except ValueError:
            target = datetime(now.year + 1, 4, 30)

    delta = target - now
    total_s = int(delta.total_seconds())
    is_today = (now.month == month and now.day == day)

    return jsonify({
        "status": "ok", "is_birthday": is_today,
        "total_seconds": total_s, "days": delta.days,
        "hours": (total_s % 86400) // 3600,
        "minutes": (total_s % 3600)  // 60,
        "seconds": total_s % 60,
        "message": f"🎉 Happy Birthday {name}! 🎂" if is_today
                   else f"{delta.days}d {(total_s%86400)//3600}h {(total_s%3600)//60}m until {name}'s birthday!",
    })

@app.route("/api/wishes")
def get_wishes():
    w_list = load_stored_wishes()
    return jsonify({"status": "ok", "count": len(w_list), "wishes": w_list})

@app.route("/api/wishlist", methods=["POST"])
def post_wish():
    body = request.get_json(silent=True) or {}
    name    = str(body.get("name",    "Anonymous")).strip()[:60]
    message = str(body.get("message", "")).strip()[:300]
    emoji   = str(body.get("emoji",   "💗")).strip()[:4]
    if not message:
        return jsonify({"status": "error", "message": "Message is required"}), 400
    wish = {"id": str(uuid.uuid4())[:8], "name": name or "Anonymous",
            "message": message, "emoji": emoji, "timestamp": datetime.now().isoformat()}
    persist_wish(wish)
    return jsonify({"status": "ok", "message": "Wish saved! 🌸", "wish": wish}), 201

@app.route("/api/reaction", methods=["POST"])
def post_reaction():
    body  = request.get_json(silent=True) or {}
    emoji = str(body.get("emoji", "💗")).strip()[:4]
    if not emoji:
        return jsonify({"status": "error", "message": "Emoji required"}), 400
    r_dict = load_stored_reactions()
    r_dict[emoji] = r_dict.get(emoji, 0) + 1
    persist_reactions(r_dict)
    return jsonify({"status": "ok", "emoji": emoji, "count": r_dict[emoji], "all": r_dict})

@app.route("/api/reactions")
def get_reactions():
    r_dict = load_stored_reactions()
    return jsonify({"status": "ok", "reactions": r_dict})

@app.route("/api/health")
def health():
    return jsonify({
        "status": "ok",
        "server": "Birthday App v2.1",
        "database": "MongoDB Atlas 🍃" if db is not None else "Local JSON Fallback",
        "time": datetime.now().isoformat()
    })

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ADMIN AUTH
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@app.route("/api/admin/login", methods=["POST"])
def admin_login():
    body = request.get_json(silent=True) or {}
    if body.get("password") == ADMIN_PASSWORD:
        session["admin_logged_in"] = True
        return jsonify({"status": "ok", "message": "Welcome, Admin! 🌸"})
    return jsonify({"status": "error", "message": "Wrong password"}), 401

@app.route("/api/admin/logout", methods=["POST"])
def admin_logout():
    session.clear()
    return jsonify({"status": "ok"})

@app.route("/api/admin/check")
def admin_check():
    return jsonify({"logged_in": bool(session.get("admin_logged_in"))})

@app.route("/api/admin/stats")
@admin_required
def admin_stats():
    now    = datetime.now()
    cfg    = load_stored_config()
    w_list = load_stored_wishes()
    r_dict = load_stored_reactions()
    target = datetime(now.year, 4, 30)
    if now > target:
        target = datetime(now.year + 1, 4, 30)
    return jsonify({"status": "ok", "stats": {
        "total_images":      len(cfg.get("images", [])),
        "total_wishes":      len(w_list),
        "total_reactions":   sum(r_dict.values()),
        "reactions_detail":  r_dict,
        "days_until":        (target - now).days,
        "is_birthday_today": (now.month == 4 and now.day == 30),
    }})

@app.route("/api/admin/config")
@admin_required
def admin_get_config():
    global config
    config = load_stored_config()
    return jsonify({"status": "ok", "data": config})

@app.route("/api/admin/config", methods=["PUT"])
@admin_required
def admin_update_config():
    global config
    config = load_stored_config()
    body = request.get_json(silent=True) or {}
    for key in ["name", "date", "year", "tagline", "title_photos", "scrapbook", "scene_photos"]:
        if key in body:
            config[key] = body[key]
    if "messages" in body and isinstance(body["messages"], dict):
        for k in ["english", "indonesian", "finale"]:
            if k in body["messages"]:
                config["messages"][k] = body["messages"][k]
    persist_config(config)
    return jsonify({"status": "ok", "message": "Config saved ✓", "data": config})

@app.route("/api/admin/images")
@admin_required
def admin_get_images():
    global config
    config = load_stored_config()
    imgs = [{"index": i, "url": url} for i, url in enumerate(config.get("images", []))]
    return jsonify({"status": "ok", "images": imgs})

@app.route("/api/admin/images/upload", methods=["POST"])
@admin_required
def admin_upload_image():
    if "file" not in request.files:
        return jsonify({"status": "error", "message": "No file provided"}), 400
    file = request.files["file"]
    if not file.filename or not allowed_file(file.filename):
        return jsonify({"status": "error", "message": "Invalid file — use jpg/png/gif/webp"}), 400
    ext      = file.filename.rsplit(".", 1)[1].lower()
    filename = f"{uuid.uuid4().hex}.{ext}"
    file.save(os.path.join(UPLOADS_DIR, filename))
    url = f"/uploads/{filename}"
    return jsonify({"status": "ok", "url": url, "filename": filename}), 201

@app.route("/api/admin/images/add", methods=["POST"])
@admin_required
def admin_add_image():
    global config
    config = load_stored_config()
    body = request.get_json(silent=True) or {}
    url  = str(body.get("url", "")).strip()
    if not url:
        return jsonify({"status": "error", "message": "URL required"}), 400
    config["images"].append(url)
    idx = len(config["images"]) - 1
    persist_config(config)
    return jsonify({"status": "ok", "message": "Image added ✓", "index": idx, "url": url}), 201

@app.route("/api/admin/images/<int:idx>", methods=["PUT"])
@admin_required
def admin_update_image(idx):
    global config
    config = load_stored_config()
    if idx < 0 or idx >= len(config.get("images", [])):
        return jsonify({"status": "error", "message": "Index out of range"}), 404
    body = request.get_json(silent=True) or {}
    url  = str(body.get("url", "")).strip()
    if not url:
        return jsonify({"status": "error", "message": "URL required"}), 400
    config["images"][idx] = url
    persist_config(config)
    return jsonify({"status": "ok", "message": f"Image #{idx} updated ✓", "url": url})

@app.route("/api/admin/images/<int:idx>", methods=["DELETE"])
@admin_required
def admin_delete_image(idx):
    global config
    config = load_stored_config()
    if idx < 0 or idx >= len(config.get("images", [])):
        return jsonify({"status": "error", "message": "Index out of range"}), 404
    removed = config["images"].pop(idx)
    for lst in [config.get("gallery", []), config.get("polaroids", [])]:
        for item in lst:
            if item["index"] == idx:
                item["index"] = 0
            elif item["index"] > idx:
                item["index"] -= 1
    persist_config(config)
    return jsonify({"status": "ok", "message": f"Image #{idx} deleted ✓", "removed": removed})

@app.route("/api/admin/images/reorder", methods=["POST"])
@admin_required
def admin_reorder_images():
    global config
    config = load_stored_config()
    body  = request.get_json(silent=True) or {}
    order = body.get("order", [])
    if len(order) != len(config.get("images", [])):
        return jsonify({"status": "error", "message": "Order length mismatch"}), 400
    old = config["images"][:]
    config["images"] = [old[i] for i in order]
    persist_config(config)
    return jsonify({"status": "ok", "message": "Reordered ✓"})

@app.route("/api/admin/gallery", methods=["PUT"])
@admin_required
def admin_update_gallery():
    global config
    config = load_stored_config()
    body = request.get_json(silent=True) or {}
    if isinstance(body.get("gallery"), list):
        config["gallery"] = body["gallery"]
        persist_config(config)
    return jsonify({"status": "ok", "gallery": config.get("gallery", [])})

@app.route("/api/admin/polaroids", methods=["PUT"])
@admin_required
def admin_update_polaroids():
    global config
    config = load_stored_config()
    body = request.get_json(silent=True) or {}
    if isinstance(body.get("polaroids"), list):
        config["polaroids"] = body["polaroids"]
        persist_config(config)
    return jsonify({"status": "ok", "polaroids": config.get("polaroids", [])})

@app.route("/api/admin/wishes")
@admin_required
def admin_get_wishes():
    w_list = load_stored_wishes()
    return jsonify({"status": "ok", "count": len(w_list), "wishes": w_list})

@app.route("/api/admin/wishes/<wish_id>", methods=["DELETE"])
@admin_required
def admin_delete_wish(wish_id):
    success = remove_stored_wish(wish_id)
    return jsonify({"status": "ok" if success else "error",
                    "message": "Deleted ✓" if success else "Not found"})

@app.route("/api/admin/wishes", methods=["DELETE"])
@admin_required
def admin_clear_wishes():
    reset_stored_wishes()
    return jsonify({"status": "ok", "message": "All wishes cleared ✓"})

@app.route("/api/admin/password", methods=["PUT"])
@admin_required
def admin_change_password():
    global ADMIN_PASSWORD
    body = request.get_json(silent=True) or {}
    if body.get("old_password") != ADMIN_PASSWORD:
        return jsonify({"status": "error", "message": "Current password incorrect"}), 403
    new = str(body.get("new_password", "")).strip()
    if len(new) < 6:
        return jsonify({"status": "error", "message": "Min 6 characters"}), 400
    ADMIN_PASSWORD = new
    return jsonify({"status": "ok", "message": "Password updated ✓"})

if __name__ == "__main__":
    print("[*] Birthday App Backend v2.1")
    print("[*] Birthday page : http://localhost:5000")
    print("[*] Profile page  : http://localhost:5000/profile")
    print("[*] Admin panel   : http://localhost:5000/admin")
    app.run(debug=True, host="0.0.0.0", port=5000)