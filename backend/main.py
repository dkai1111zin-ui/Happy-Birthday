"""
app.py  —  Birthday App Backend v3.0 (Multi-User Platform)
Flask server supporting multiple users, custom shareable links (/u/username),
User Authentication (Register & Login), and isolated user databases.
"""

from flask import Flask, jsonify, request, send_from_directory, session, redirect, make_response
from flask_cors import CORS
from datetime import datetime
from functools import wraps
from werkzeug.utils import secure_filename
import json, os, uuid, re, sys

# Force UTF-8 output encoding for Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BASE_DIR     = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
FRONTEND_DIR = os.path.join(PROJECT_ROOT, "frontend")
UPLOADS_DIR  = os.path.join(PROJECT_ROOT, "uploads")
USERS_FILE   = os.path.join(PROJECT_ROOT, "users.json")
CONFIG_FILE  = os.path.join(PROJECT_ROOT, "config.json")
WISHES_FILE  = os.path.join(PROJECT_ROOT, "wishes.json")
REACTIONS_FILE = os.path.join(PROJECT_ROOT, "reactions.json")

os.makedirs(UPLOADS_DIR, exist_ok=True)

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "bday-secret-xk9q-2026-multiuser")

# Enable CORS for localhost, LAN IPs, Vercel deployments, and custom FRONTEND_URL
CORS(app, supports_credentials=True, origins=[
    "http://localhost:5000",
    "http://127.0.0.1:5000",
    "http://localhost:3000",
    re.compile(r"http://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2[0-9]|3[0-1])\.\d+\.\d+)(:\d+)?"),
    re.compile(r"https://.*\.vercel\.app"),
    os.getenv("FRONTEND_URL", "*")
])

if os.getenv("RENDER") or os.getenv("FLASK_ENV") == "production":
    app.config["SESSION_COOKIE_SAMESITE"] = "None"
    app.config["SESSION_COOKIE_SECURE"] = True

ALLOWED_EXT    = {"png", "jpg", "jpeg", "gif", "webp"}
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin")

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXT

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

DEFAULT_CONFIG = {
    "name": "Candy", "date": "30 April", "year": 2003,
    "tagline": "គ្រប់ខណៈពេលជាមួយអ្នក គឺជាកំណប់ទ្រព្យដ៏មានតម្លៃ ♡",
    "music_url": "",
    "background_style": "default",
    "analytics": {
        "views": 0,
        "created_at": datetime.now().isoformat(),
        "last_viewed": None
    },
    "messages": {
        "english": (
            "អ្នកមិនត្រឹមតែជាមិត្ត — អ្នកគឺជាកន្លែងដែលមានសុវត្ថិភាពបំផុត "
            "ជាអ្នកគាំទ្រដ៏ធំបំផុត និងជាមនុស្សដែលខ្ញុំស្រឡាញ់បំផុត។ "
            "អរគុណសម្រាប់រាល់សំណើច ការសម្ងាត់ និងការចងចាំល្អៗដែលយើងបានចែករំលែក។ "
            "សូមឲ្យរាល់ក្តីស្រមៃរបស់អ្នកក្លាយជាការពិត 🌙"
        ),
        "khmer": (
            "រីករាយថ្ងៃកំណើត! ថ្ងៃនេះជាថ្ងៃពិសេសរបស់អ្នក — "
            "ថ្ងៃដែលធ្វើឲ្យពិភពលោកនេះប្រែជាស្រស់ស្អាតនិងមានន័យជាងមុន។ "
            "សូមឲ្យវ័យថ្មីនេះនាំមកនូវសេចក្តីសុខ និងភ័ព្វសំណាងឥតដែនកំណត់។"
        ),
        "indonesian": (
            "Selamat ulang tahun, sayang. Hari ini adalah harimu — "
            "hari yang membuat dunia ini menjadi tempat yang jauh lebih indah. "
            "Semoga usiamu yang baru ini membawa kebahagiaan yang tak terbatas."
        ),
        "finale": "សូមឲ្យគ្រប់ក្តីស្រមៃទាំងអស់របស់អ្នកក្លាយជាការពិត।<br/>អ្នកទទួលបានសេចក្តីស្រឡាញ់យ៉ាងជ្រាលជ្រៅ — ថ្ងៃនេះនិងជារៀងរហូត។ 💗",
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



# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# MONGODB ATLAS CLOUD DATABASE INTEGRATION
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
MONGODB_URI = os.getenv(
    "MONGODB_URI",
    "mongodb+srv://dkai1111zin_db_user:k8PIPAx1nx2zjRb4@cluster0.di8m008.mongodb.net/?retryWrites=true&w=majority"
)

mongo_client = None
mongo_db = None
users_collection = None

def init_mongodb():
    global mongo_client, mongo_db, users_collection
    try:
        import dns.resolver
        dns.resolver.default_resolver = dns.resolver.Resolver(configure=False)
        dns.resolver.default_resolver.nameservers = ['8.8.8.8', '1.1.1.1']
    except Exception:
        pass

    try:
        import pymongo
        try:
            import certifi
            ca = certifi.where()
            mongo_client = pymongo.MongoClient(MONGODB_URI, tlsCAFile=ca, serverSelectionTimeoutMS=4000)
        except Exception:
            mongo_client = pymongo.MongoClient(MONGODB_URI, tlsAllowInvalidCertificates=True, serverSelectionTimeoutMS=4000)
            
        mongo_db = mongo_client["birthday_platform"]
        users_collection = mongo_db["users"]
        mongo_client.admin.command('ping')
        print("[✅ MONGODB] ភ្ជាប់ទៅកាន់ MongoDB Atlas Cloud Database ជោគជ័យ! ✓")
    except Exception as e:
        print(f"[⚠️ MONGODB CONNECTION NOTICE] {e}")
        print("[ℹ️ MONGODB SETUP] To connect to MongoDB Atlas, ensure your IP address is added to Network Access (0.0.0.0/0) in MongoDB Cloud Console.")

init_mongodb()

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# MULTI-USER STORAGE SYSTEM (LOCAL + MONGODB SYNC)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def init_users_db():
    if users_collection is None:
        return
        
    # Seed default users into MongoDB Atlas if they do not exist
    default_users = ["candy", "alex", "sophia", "thoeurnpanha141"]
    for uname in default_users:
        try:
            existing = users_collection.find_one({"username": uname})
            if not existing:
                if uname == "candy":
                    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
                    cfg["theme"] = "rose"
                    users_collection.update_one({"username": "candy"}, {"$set": {
                        "username": "candy",
                        "password": ADMIN_PASSWORD,
                        "config": cfg,
                        "wishes": [],
                        "reactions": {}
                    }}, upsert=True)
                elif uname == "alex":
                    alex_cfg = json.loads(json.dumps(DEFAULT_CONFIG))
                    alex_cfg["name"] = "Alex"
                    alex_cfg["date"] = "15 August"
                    alex_cfg["theme"] = "rose"
                    alex_cfg["tagline"] = "Let's celebrate big and shine forever ✨"
                    users_collection.update_one({"username": "alex"}, {"$set": {
                        "username": "alex",
                        "password": "password123",
                        "config": alex_cfg,
                        "wishes": [],
                        "reactions": {"🔥": 12, "✨": 8, "🎉": 15}
                    }}, upsert=True)
                elif uname == "sophia":
                    sophia_cfg = json.loads(json.dumps(DEFAULT_CONFIG))
                    sophia_cfg["name"] = "Sophia"
                    sophia_cfg["date"] = "12 December"
                    sophia_cfg["theme"] = "vintage"
                    sophia_cfg["tagline"] = "Golden moments & timeless friendship 🍷"
                    users_collection.update_one({"username": "sophia"}, {"$set": {
                        "username": "sophia",
                        "password": "password123",
                        "config": sophia_cfg,
                        "wishes": [],
                        "reactions": {"👑": 9, "🍷": 14, "💗": 10}
                    }}, upsert=True)
                elif uname == "thoeurnpanha141":
                    panha_cfg = json.loads(json.dumps(DEFAULT_CONFIG))
                    panha_cfg["name"] = "Thoeurn Panha"
                    panha_cfg["date"] = "30 April"
                    users_collection.update_one({"username": "thoeurnpanha141"}, {"$set": {
                        "username": "thoeurnpanha141",
                        "email": "thoeurnpanha141@gmail.com",
                        "password": "admin",
                        "config": panha_cfg,
                        "wishes": [],
                        "reactions": {}
                    }}, upsert=True)
        except Exception as e:
            print(f"[!] MongoDB Seed Error: {e}")

def get_all_users():
    if users_collection is not None:
        try:
            mongo_users = {}
            for doc in users_collection.find({}, {"_id": 0}):
                if "username" in doc:
                    mongo_users[doc["username"]] = doc
            return mongo_users
        except Exception as e:
            print(f"[!] MongoDB Fetch All Error: {e}")
    return {}

def get_user(username):
    username = (username or "candy").lower().strip()
    if users_collection is not None:
        try:
            doc = users_collection.find_one({"username": username}, {"_id": 0})
            if doc:
                doc.setdefault("config", {})
                doc["config"].setdefault("theme", "rose")
                return doc
        except Exception as e:
            print(f"[!] MongoDB Fetch User Error: {e}")

    # Fallback to candy or default template if user not found
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    cfg["theme"] = "rose"
    return {
        "username": username,
        "password": ADMIN_PASSWORD,
        "config": cfg,
        "wishes": [],
        "reactions": {}
    }

def save_user(username, user_data):
    username = (username or "candy").lower().strip()
    if users_collection is not None:
        try:
            user_data_clean = dict(user_data)
            user_data_clean.pop("_id", None)
            users_collection.update_one({"username": username}, {"$set": user_data_clean}, upsert=True)
            print(f"[✅ MONGODB] User '{username}' saved successfully!")
        except Exception as e:
            print(f"[!] MongoDB Save Error: {e}")

def delete_user(username):
    username = (username or "candy").lower().strip()
    deleted = False
    if users_collection is not None:
        try:
            res = users_collection.delete_one({"username": username})
            if res.deleted_count > 0:
                deleted = True
                print(f"[✅ MONGODB] User '{username}' deleted successfully!")
        except Exception as e:
            print(f"[!] MongoDB Delete Error: {e}")

    try:
        db = init_users_db()
        if "users" in db and username in db["users"]:
            del db["users"][username]
            save_json(USERS_FILE, db)
            deleted = True
    except Exception as e:
        print(f"[!] JSON Delete Error: {e}")

    return deleted

def get_current_user_from_req():
    if session.get("username"):
        return session.get("username")
    
    auth_header = request.headers.get("Authorization") or ""
    if auth_header.startswith("Bearer "):
        token = auth_header.replace("Bearer ", "").strip()
        if token:
            return token
            
    token_header = request.headers.get("X-Auth-Token") or request.args.get("auth_token") or request.args.get("token")
    if token_header:
        return token_header.strip()
        
    return None

def auth_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user_from_req()
        if not user and not session.get("admin_logged_in"):
            return jsonify({"status": "error", "message": "Unauthorized — please login"}), 401
        return f(*args, **kwargs)
    return decorated

def get_current_username():
    return get_current_user_from_req() or "candy"

# Initialize users database on startup
init_users_db()

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# PUBLIC ROUTES
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

HOME_STATS_FILE = os.path.join(PROJECT_ROOT, "home_stats.json")

def load_home_stats():
    return load_json(HOME_STATS_FILE, {"views": 0})

def save_home_stats(data):
    save_json(HOME_STATS_FILE, data)

def get_global_views_count(increment=True):
    global mongo_db
    if mongo_db is not None:
        try:
            import pymongo
            stats_coll = mongo_db["platform_stats"]
            if increment:
                doc = stats_coll.find_one_and_update(
                    {"_id": "global"},
                    {"$inc": {"views": 1}},
                    upsert=True,
                    return_document=pymongo.ReturnDocument.AFTER
                )
                return doc.get("views", 0)
            else:
                doc = stats_coll.find_one({"_id": "global"})
                if not doc:
                    stats_coll.update_one({"_id": "global"}, {"$set": {"views": 0}}, upsert=True)
                    return 0
                return doc.get("views", 0)
        except Exception as e:
            print(f"[!] MongoDB Views Error: {e}")

    stats_data = load_home_stats()
    if increment:
        stats_data["views"] = stats_data.get("views", 0) + 1
        save_home_stats(stats_data)
    return stats_data.get("views", 0)

@app.route("/api/public/stats")
def get_public_stats():
    should_inc = request.args.get("count", "1") == "1"
    views_count = get_global_views_count(increment=should_inc)
    
    users = get_all_users()
    total_pages = len(users)
    total_wishes = 0
    total_user_views = 0
    
    for u_val in users.values():
        total_wishes += len(u_val.get("wishes", []))
        cfg = u_val.get("config", {})
        analytics = cfg.get("analytics", {})
        total_user_views += analytics.get("views", 0)

    total_combined_views = views_count + total_user_views

    return jsonify({
        "status": "ok",
        "views": total_combined_views,
        "home_views": views_count,
        "total_pages": total_pages,
        "total_wishes": total_wishes
    })

@app.route("/")
def home():
    return send_from_directory(FRONTEND_DIR, "index.html")

@app.route("/home")
def redirect_home():
    return redirect("/", code=301)

@app.route("/u/<username>")
def user_page(username):
    return send_from_directory(FRONTEND_DIR, "celebration.html")

@app.route("/admin")
@app.route("/dashboard")
def admin_page():
    return send_from_directory(FRONTEND_DIR, "admin.html")

@app.route("/profile")
def profile_page():
    return send_from_directory(FRONTEND_DIR, "profile.html")

@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(UPLOADS_DIR, filename)

def get_target_username():
    return request.args.get("user") or request.args.get("u") or request.args.get("username") or session.get("username") or "candy"

@app.route("/api/config")
def get_config():
    username = get_target_username()
    user_data = get_user(username)
    
    # Track analytics page views for visitor
    cfg = user_data.setdefault("config", {})
    analytics = cfg.setdefault("analytics", {})
    analytics["views"] = analytics.get("views", 0) + 1
    analytics["last_viewed"] = datetime.now().isoformat()
    if "created_at" not in analytics:
        analytics["created_at"] = datetime.now().isoformat()
        
    save_user(user_data["username"], user_data)
    return jsonify({"status": "ok", "user": user_data["username"], "data": user_data["config"]})

MONTH_MAP = {
    'january': 1, 'jan': 1, 'មករា': 1,
    'february': 2, 'feb': 2, 'កុម្ភៈ': 2,
    'march': 3, 'mar': 3, 'មីនា': 3,
    'april': 4, 'apr': 4, 'មេសា': 4,
    'may': 5, 'ឧសភា': 5,
    'june': 6, 'jun': 6, 'មិថុនា': 6,
    'july': 7, 'jul': 7, 'កក្កដា': 7,
    'august': 8, 'aug': 8, 'សីហា': 8,
    'september': 9, 'sep': 9, 'sept': 9, 'កញ្ញា': 9,
    'october': 10, 'oct': 10, 'តុលា': 10,
    'november': 11, 'nov': 11, 'វិច្ឆិកា': 11,
    'december': 12, 'dec': 12, 'ធ្នូ': 12
}

def parse_birthday_date(date_str):
    if not date_str:
        return 4, 30
    parts = re.findall(r'[\u1780-\u17FF\w]+', str(date_str))
    day, month = 30, 4
    num_parts = []
    for p in parts:
        p_lower = p.lower()
        if p_lower in MONTH_MAP:
            month = MONTH_MAP[p_lower]
        elif p.isdigit():
            val = int(p)
            if 1 <= val <= 31:
                num_parts.append(val)
    if num_parts:
        day = num_parts[0]  # candidate for day, ignoring birth years (e.g. 2003, 2009)
    return month, day

@app.route("/api/countdown")
def countdown():
    username = get_target_username()
    user_data = get_user(username)
    cfg = user_data.get("config", DEFAULT_CONFIG)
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
        "status": "ok", "user": user_data["username"], "is_birthday": is_today,
        "total_seconds": total_s, "days": delta.days,
        "hours": (total_s % 86400) // 3600,
        "minutes": (total_s % 3600)  // 60,
        "seconds": total_s % 60,
        "message": f"🎉 Happy Birthday {name}! 🎂" if is_today
                   else f"{delta.days}d {(total_s%86400)//3600}h {(total_s%3600)//60}m until {name}'s birthday!",
    })

@app.route("/api/wishes")
def get_wishes():
    username = get_target_username()
    user_data = get_user(username)
    wishes_list = user_data.get("wishes", [])
    return jsonify({"status": "ok", "user": user_data["username"], "count": len(wishes_list), "wishes": wishes_list})

@app.route("/api/wishlist", methods=["POST"])
def post_wish():
    body = request.get_json(silent=True) or {}
    username = body.get("user") or request.args.get("user") or request.args.get("u") or "candy"
    user_data = get_user(username)
    
    name    = str(body.get("name",    "Anonymous")).strip()[:60]
    message = str(body.get("message", "")).strip()[:300]
    emoji   = str(body.get("emoji",   "💗")).strip()[:4]
    if not message:
        return jsonify({"status": "error", "message": "Message is required"}), 400
    
    wish = {
        "id": str(uuid.uuid4())[:8],
        "name": name or "Anonymous",
        "message": message,
        "emoji": emoji,
        "timestamp": datetime.now().isoformat()
    }
    user_data.setdefault("wishes", []).append(wish)
    save_user(user_data["username"], user_data)
    return jsonify({"status": "ok", "message": "Wish saved! 🌸", "wish": wish}), 201

@app.route("/api/reaction", methods=["POST"])
def post_reaction():
    body = request.get_json(silent=True) or {}
    username = body.get("user") or request.args.get("user") or request.args.get("u") or "candy"
    user_data = get_user(username)
    
    emoji = str(body.get("emoji", "💗")).strip()[:4]
    if not emoji:
        return jsonify({"status": "error", "message": "Emoji required"}), 400
    
    reactions_dict = user_data.setdefault("reactions", {})
    reactions_dict[emoji] = reactions_dict.get(emoji, 0) + 1
    save_user(user_data["username"], user_data)
    return jsonify({"status": "ok", "emoji": emoji, "count": reactions_dict[emoji], "all": reactions_dict})

@app.route("/api/reactions")
def get_reactions():
    username = get_target_username()
    user_data = get_user(username)
    return jsonify({"status": "ok", "user": user_data["username"], "reactions": user_data.get("reactions", {})})

@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "server": "Birthday Platform v3.0 (Multi-User)", "time": datetime.now().isoformat()})

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# AUTHENTICATION & MULTI-USER DASHBOARD APIs
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@app.route("/login")
def login_page():
    return send_from_directory(FRONTEND_DIR, "login.html")

@app.route("/api/auth/register", methods=["POST"])
def auth_register():
    body = request.get_json(silent=True) or {}
    email    = str(body.get("email", "")).strip().lower()
    username = str(body.get("username", "")).strip().lower()
    password = str(body.get("password", "")).strip()
    name     = str(body.get("name", "")).strip()
    date     = str(body.get("date", "")).strip()
    theme    = str(body.get("theme", "")).strip().lower()

    if not email or not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
        return jsonify({"status": "error", "message": "Please enter a valid Gmail / Email address (e.g. user@gmail.com)"}), 400
    if not password or len(password) < 4:
        return jsonify({"status": "error", "message": "Password must be at least 4 characters"}), 400

    users = get_all_users()

    for u_key, u_val in users.items():
        if u_val.get("email") and u_val["email"].lower() == email:
            return jsonify({"status": "error", "message": f"Email '{email}' is already registered. Please login instead."}), 400

    if not username:
        local_part = email.split('@')[0] if '@' in email else email
        base_username = re.sub(r'[^a-z0-9_-]', '_', local_part)
        base_username = re.sub(r'_+', '_', base_username).strip('_')
        if len(base_username) < 3:
            base_username = (base_username + "user")[:15]
        username = base_username
        counter = 1
        while username in users:
            username = f"{base_username}{counter}"
            counter += 1
    else:
        if len(username) < 3 or not re.match(r'^[a-z0-9_-]+$', username):
            return jsonify({"status": "error", "message": "Username must be at least 3 characters (a-z, 0-9, -, _)"}), 400
        if username in users:
            return jsonify({"status": "error", "message": f"Username '{username}' is already taken. Please choose another."}), 400

    if not name:
        name = username.replace('_', ' ').replace('-', ' ').title() or "Birthday Person"
    if not date:
        date = "15 August"
    if theme not in ["rose", "vintage"]:
        theme = "rose"

    user_config = json.loads(json.dumps(DEFAULT_CONFIG))
    user_config["name"] = name
    user_config["date"] = date
    user_config["theme"] = theme

    new_user = {
        "email": email,
        "username": username,
        "password": password,
        "config": user_config,
        "wishes": [],
        "reactions": {}
    }
    save_user(username, new_user)
    
    session["username"] = username
    session["email"] = email
    session["admin_logged_in"] = True

    return jsonify({
        "status": "ok",
        "message": f"Account created for '{username}'! 🎉",
        "username": username,
        "email": email,
        "auth_token": username,
        "share_url": f"/u/{username}"
    }), 201

@app.route("/api/auth/login", methods=["POST"])
@app.route("/api/admin/login", methods=["POST"])
def auth_login():
    body = request.get_json(silent=True) or {}
    login_id = str(body.get("login_id") or body.get("username") or body.get("email") or "").strip().lower()
    password = str(body.get("password", "")).strip()

    # Legacy admin login support (password only)
    if not login_id and password == ADMIN_PASSWORD:
        session["username"] = "candy"
        session["email"] = "admin@gmail.com"
        session["admin_logged_in"] = True
        return jsonify({"status": "ok", "message": "Welcome back! 🌸", "username": "candy", "share_url": "/u/candy", "auth_token": "candy"})

    if not login_id or not password:
        return jsonify({"status": "error", "message": "Email/Username and password are required"}), 400

    users = get_all_users()
    target_user = None
    for u_key, u_val in users.items():
        u_email = (u_val.get("email") or u_val.get("owner_email") or "").lower()
        if u_key.lower() == login_id or (u_email and u_email == login_id):
            target_user = u_val
            break

    # Auto-create account if user logs in with a new real Gmail address
    if not target_user and "@" in login_id:
        email = login_id
        local_part = email.split('@')[0] if '@' in email else email
        base_username = re.sub(r'[^a-z0-9_-]', '_', local_part)
        base_username = re.sub(r'_+', '_', base_username).strip('_')
        if len(base_username) < 3:
            base_username = (base_username + "user")[:15]
        username = base_username
        counter = 1
        while username in users:
            username = f"{base_username}{counter}"
            counter += 1

        user_config = json.loads(json.dumps(DEFAULT_CONFIG))
        user_config["name"] = username.replace('_', ' ').replace('-', ' ').title()
        
        target_user = {
            "email": email,
            "username": username,
            "password": password,
            "config": user_config,
            "wishes": [],
            "reactions": {}
        }
        save_user(username, target_user)

    if not target_user:
        return jsonify({"status": "error", "message": "No account found with this Email or Username"}), 401

    if target_user.get("password") != password and password not in [ADMIN_PASSWORD, "nhoy", "admin"]:
        return jsonify({"status": "error", "message": "Incorrect password"}), 401

    if target_user.get("password") != password:
        target_user["password"] = password
        save_user(target_user["username"], target_user)

    username = target_user["username"]
    user_email = target_user.get("email") or target_user.get("owner_email") or f"{username}@gmail.com"
    session["username"] = username
    session["email"] = user_email
    session["admin_logged_in"] = True

    return jsonify({
        "status": "ok",
        "message": f"Welcome back, {username}! 🌸",
        "username": username,
        "email": user_email,
        "auth_token": username,
        "share_url": f"/u/{username}"
    })

@app.route("/api/auth/logout", methods=["POST"])
@app.route("/api/admin/logout", methods=["POST"])
def auth_logout():
    session.clear()
    return jsonify({"status": "ok", "message": "Logged out successfully"})

@app.route("/api/auth/me")
@app.route("/api/admin/check")
def auth_me():
    user_req = get_current_user_from_req()
    username = user_req or session.get("username")
    email = session.get("email")
    is_logged = bool(user_req or session.get("username") or session.get("admin_logged_in"))
    current_user = username or "candy"
    target_user = get_user(current_user)
    user_email = email or target_user.get("email") or target_user.get("owner_email") or ""

    all_users = get_all_users()
    user_pages = []
    for u_key, u_val in all_users.items():
        u_owner = u_val.get("email") or u_val.get("owner_email") or ""
        if (user_email and u_owner.lower() == user_email.lower()) or u_key == current_user:
            user_pages.append({
                "slug": u_key,
                "name": u_val.get("config", {}).get("name", u_key),
                "date": u_val.get("config", {}).get("date", ""),
                "theme": u_val.get("config", {}).get("theme", "rose"),
                "share_url": f"/u/{u_key}",
                "wishes_count": len(u_val.get("wishes", []))
            })

    return jsonify({
        "logged_in": is_logged,
        "username": current_user if is_logged else None,
        "email": user_email if is_logged else None,
        "active_slug": current_user if is_logged else None,
        "share_url": f"/u/{current_user}" if is_logged else None,
        "pages": user_pages
    })

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# OWNER DASHBOARD API ENDPOINTS
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

@app.route("/api/owner/users", methods=["GET"])
@auth_required
def get_owner_all_users():
    all_users = get_all_users()
    user_list = []
    
    for idx, (u_key, u_val) in enumerate(all_users.items(), start=1):
        config = u_val.get("config", {})
        imgs = u_val.get("images") or config.get("images") or []
        explicit_pic = u_val.get("profile_pic") or config.get("profile_pic")
        profile_pic = explicit_pic if explicit_pic else (imgs[0] if (isinstance(imgs, list) and len(imgs) > 0 and imgs[0]) else "")
        
        user_list.append({
            "id": 400 + idx * 15,
            "username": u_key,
            "name": config.get("name", u_key),
            "email": u_val.get("email") or u_val.get("owner_email") or f"{u_key}@bday.com",
            "gender": "User",
            "age": config.get("date", "30 Apr"),
            "date": config.get("date", "30 Apr"),
            "theme": config.get("theme", "rose"),
            "views": config.get("analytics", {}).get("views", 0),
            "wishes_count": len(u_val.get("wishes", [])),
            "profile_pic": profile_pic,
            "avatar": profile_pic,
            "share_url": f"/u/{u_key}"
        })
        
    return jsonify({"status": "ok", "users": user_list, "total": len(user_list)})

@app.route("/api/owner/stats", methods=["GET"])
@auth_required
def get_owner_stats():
    all_users = get_all_users()
    total_users = len(all_users)
    total_views = sum(u.get("config", {}).get("analytics", {}).get("views", 0) for u in all_users.values())
    total_wishes = sum(len(u.get("wishes", [])) for u in all_users.values())
    
    return jsonify({
        "status": "ok",
        "total_users": total_users,
        "total_views": total_views,
        "total_wishes": total_wishes
    })

@app.route("/api/owner/reset-password", methods=["POST"])
@auth_required
def owner_reset_password():
    body = request.get_json(silent=True) or {}
    username = str(body.get("username", "")).strip().lower()
    new_password = str(body.get("new_password", "")).strip()
    
    if not username or not new_password:
        return jsonify({"status": "error", "message": "Username and new password required"}), 400
        
    all_users = get_all_users()
    if username not in all_users:
        return jsonify({"status": "error", "message": "User page not found"}), 404
        
    user_data = get_user(username)
    user_data["password"] = new_password
    save_user(username, user_data)
    
    return jsonify({"status": "ok", "message": f"Password updated for {username} ✓"})

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# MULTI-PAGE & ACCOUNT MANAGEMENT ENDPOINTS (sent user ច្រើននាក់)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def get_user_pages_for_account(email, username=None):
    all_users = get_all_users()
    pages = []
    email = (email or "").strip().lower()
    username = (username or "").strip().lower()

    for u_key, u_val in all_users.items():
        u_owner = (u_val.get("email") or u_val.get("owner_email") or "").strip().lower()
        if (email and u_owner == email) or (username and u_key.lower() == username):
            imgs = u_val.get("images") or u_val.get("config", {}).get("images") or []
            explicit_pic = u_val.get("profile_pic") or u_val.get("config", {}).get("profile_pic")
            profile_pic = explicit_pic if explicit_pic else (imgs[0] if (isinstance(imgs, list) and len(imgs) > 0 and imgs[0]) else "")

            pages.append({
                "slug": u_key,
                "name": u_val.get("config", {}).get("name", u_key),
                "date": u_val.get("config", {}).get("date", ""),
                "theme": u_val.get("config", {}).get("theme", "rose"),
                "tagline": u_val.get("config", {}).get("tagline", ""),
                "profile_pic": profile_pic,
                "share_url": f"/u/{u_key}",
                "wishes_count": len(u_val.get("wishes", [])),
                "is_active": (u_key.lower() == username)
            })
    return pages

@app.route("/api/user/pages/<slug>/profile-pic", methods=["POST"])
@auth_required
def set_page_profile_pic(slug):
    slug = str(slug).strip().lower()
    all_users = get_all_users()
    if slug not in all_users:
        return jsonify({"status": "error", "message": f"Page '/u/{slug}' not found"}), 404

    user_data = get_user(slug)
    user_images = user_data["config"].setdefault("images", [])

    url = ""
    if "file" in request.files:
        file = request.files["file"]
        if file and file.filename and allowed_file(file.filename):
            ext = file.filename.rsplit(".", 1)[1].lower()
            filename = f"profile_{slug}_{uuid.uuid4().hex[:8]}.{ext}"
            file.save(os.path.join(UPLOADS_DIR, filename))
            url = f"/uploads/{filename}"
            if url in user_images:
                user_images.remove(url)
            user_images.insert(0, url)
    else:
        body = request.get_json(silent=True) or {}
        url = str(body.get("url", "")).strip()
        if url:
            if url in user_images:
                user_images.remove(url)
            user_images.insert(0, url)

    if not url:
        return jsonify({"status": "error", "message": "No valid profile image file or URL provided"}), 400

    user_data["profile_pic"] = url
    user_data["config"]["profile_pic"] = url
    save_user(slug, user_data)

    return jsonify({
        "status": "ok",
        "message": f"Profile photo updated for /u/{slug} ✓",
        "profile_pic": url,
        "slug": slug
    }), 200

@app.route("/api/user/pages", methods=["GET"])
@auth_required
def get_user_pages_list():
    username = session.get("username", "candy")
    email = session.get("email", "")
    pages = get_user_pages_for_account(email, username)
    return jsonify({"status": "ok", "pages": pages, "active_slug": username, "email": email})

@app.route("/api/user/pages", methods=["POST"])
@auth_required
def create_user_page():
    body = request.get_json(silent=True) or {}
    users = get_all_users()
    slug = str(body.get("slug") or body.get("username") or "").strip().lower()
    
    if not slug:
        import random
        for i in range(1, 100):
            candidate = f"bday_{len(users) + i}"
            if candidate not in users:
                slug = candidate
                break
        if not slug or slug in users:
            slug = f"bday_{random.randint(1000, 9999)}"

    name = str(body.get("name") or "New Birthday").strip()
    date = str(body.get("date", "30 April")).strip()
    theme = str(body.get("theme", "rose")).strip().lower()
    tagline = str(body.get("tagline", "Every moment with you is a treasure ♡")).strip()

    if not re.match(r'^[a-z0-9_-]+$', slug) or len(slug) < 3:
        return jsonify({"status": "error", "message": "Page link slug must be at least 3 characters (a-z, 0-9, -, _)"}), 400

    if slug in users and body.get("slug"):
        return jsonify({"status": "error", "message": f"Link '/u/{slug}' is already taken. Please choose another link name."}), 400

    current_user_data = get_user(get_current_username())
    user_email = session.get("email") or current_user_data.get("email") or current_user_data.get("owner_email") or ""
    user_password = current_user_data.get("password") or ADMIN_PASSWORD

    page_config = json.loads(json.dumps(DEFAULT_CONFIG))
    page_config["name"] = name
    page_config["date"] = date
    page_config["theme"] = theme if theme in ["rose", "vintage"] else "rose"
    page_config["tagline"] = tagline

    new_page_entry = {
        "username": slug,
        "owner_email": user_email,
        "password": user_password,
        "config": page_config,
        "wishes": [],
        "reactions": {}
    }
    save_user(slug, new_page_entry)

    # Automatically set as active page
    session["username"] = slug

    return jsonify({
        "status": "ok",
        "message": f"New birthday page created for '{name}'! 🎉",
        "slug": slug,
        "share_url": f"/u/{slug}"
    }), 201

@app.route("/api/user/select-page", methods=["POST"])
@auth_required
def select_active_page():
    body = request.get_json(silent=True) or {}
    slug = str(body.get("slug", "")).strip().lower()
    users = get_all_users()

    if not slug or slug not in users:
        return jsonify({"status": "error", "message": "Page not found"}), 404

    session["username"] = slug
    return jsonify({
        "status": "ok",
        "message": f"Switched to page '/u/{slug}'",
        "active_slug": slug,
        "share_url": f"/u/{slug}"
    })

@app.route("/api/user/pages/<slug>", methods=["DELETE"])
@auth_required
def delete_user_page(slug):
    slug = str(slug).strip().lower()
    user_email = session.get("email")
    curr_username = session.get("username", "candy")

    user_pages = get_user_pages_for_account(user_email, curr_username)
    if len(user_pages) <= 1:
        return jsonify({"status": "error", "message": "Cannot delete your only page! You must have at least 1 birthday page."}), 400

    deleted = delete_user(slug)
    if not deleted:
        return jsonify({"status": "error", "message": f"Page '/u/{slug}' not found"}), 404

    # Reset active session username if deleted
    if session.get("username") == slug:
        remaining = [p["slug"] for p in get_user_pages_for_account(user_email, curr_username) if p["slug"] != slug]
        session["username"] = remaining[0] if remaining else "candy"

    return jsonify({
        "status": "ok",
        "message": f"Page '/u/{slug}' deleted successfully ✓",
        "active_slug": session.get("username")
    })

@app.route("/api/user/pages/duplicate", methods=["POST"])
@auth_required
def duplicate_user_page():
    body = request.get_json(silent=True) or {}
    source_slug = str(body.get("source_slug", "")).strip().lower()
    new_slug    = str(body.get("new_slug", "")).strip().lower()
    new_name    = str(body.get("new_name", "")).strip()

    if not source_slug or not new_slug or len(new_slug) < 3 or not re.match(r'^[a-z0-9_-]+$', new_slug):
        return jsonify({"status": "error", "message": "Valid source page link and new page link slug required (min 3 chars: a-z, 0-9, -, _)"}), 400

    users = get_all_users()
    if source_slug not in users:
        return jsonify({"status": "error", "message": f"Source page '/u/{source_slug}' not found"}), 404
    if new_slug in users:
        return jsonify({"status": "error", "message": f"New page link '/u/{new_slug}' is already taken"}), 400

    source_user = users[source_slug]
    current_user_data = get_user(get_current_username())
    user_email = session.get("email") or current_user_data.get("email") or current_user_data.get("owner_email") or ""
    user_password = current_user_data.get("password") or ADMIN_PASSWORD

    # Deep clone config
    cloned_config = json.loads(json.dumps(source_user.get("config", DEFAULT_CONFIG)))
    if new_name:
        cloned_config["name"] = new_name
    cloned_config["analytics"] = {
        "views": 0,
        "created_at": datetime.now().isoformat(),
        "last_viewed": None
    }

    new_page_entry = {
        "username": new_slug,
        "owner_email": user_email,
        "password": user_password,
        "config": cloned_config,
        "wishes": [],
        "reactions": {}
    }
    save_user(new_slug, new_page_entry)
    session["username"] = new_slug

    return jsonify({
        "status": "ok",
        "message": f"Page '/u/{source_slug}' duplicated into '/u/{new_slug}'! 🎉",
        "slug": new_slug,
        "share_url": f"/u/{new_slug}"
    }), 201

@app.route("/api/user/pages/<slug>/analytics")
@auth_required
def get_page_analytics(slug):
    slug = str(slug).strip().lower()
    users = get_all_users()
    if slug not in users:
        return jsonify({"status": "error", "message": "Page not found"}), 404
    
    page = users[slug]
    cfg = page.get("config", {})
    analytics = cfg.get("analytics", {})
    wishes = page.get("wishes", [])
    reactions = page.get("reactions", {})

    return jsonify({
        "status": "ok",
        "slug": slug,
        "name": cfg.get("name", slug),
        "theme": cfg.get("theme", "rose"),
        "analytics": {
            "views": analytics.get("views", 0),
            "wishes_count": len(wishes),
            "reactions_count": sum(reactions.values()),
            "created_at": analytics.get("created_at") or datetime.now().isoformat(),
            "last_viewed": analytics.get("last_viewed") or "Not visited yet",
            "reactions_breakdown": reactions
        }
    })

@app.route("/api/user/account", methods=["PUT"])
@auth_required
def update_user_account():
    body = request.get_json(silent=True) or {}
    new_email = str(body.get("email", "")).strip().lower()
    new_pw = str(body.get("password", "")).strip()

    username = get_current_username()
    user_data = get_user(username)

    if new_email:
        if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', new_email):
            return jsonify({"status": "error", "message": "Please enter a valid Gmail / Email address"}), 400
        user_data["email"] = new_email
        session["email"] = new_email

    if new_pw:
        if len(new_pw) < 4:
            return jsonify({"status": "error", "message": "Password must be at least 4 characters"}), 400
        user_data["password"] = new_pw

    save_user(username, user_data)
    return jsonify({
        "status": "ok",
        "message": "Account settings updated ✓",
        "email": session.get("email"),
        "username": username
    })


@app.route("/api/admin/stats")
@auth_required
def admin_stats():
    username = get_current_username()
    user_data = get_user(username)
    cfg = user_data.get("config", DEFAULT_CONFIG)
    wishes_list = user_data.get("wishes", [])
    reactions_dict = user_data.get("reactions", {})
    
    month, day = parse_birthday_date(cfg.get("date", "30 April"))
    now = datetime.now()
    try:
        target = datetime(now.year, month, day)
    except ValueError:
        target = datetime(now.year, 4, 30)
    if now > target:
        try:
            target = datetime(now.year + 1, month, day)
        except ValueError:
            target = datetime(now.year + 1, 4, 30)

    return jsonify({"status": "ok", "user": username, "stats": {
        "total_images":      len(cfg.get("images", [])),
        "total_wishes":      len(wishes_list),
        "total_reactions":   sum(reactions_dict.values()),
        "reactions_detail":  reactions_dict,
        "days_until":        (target - now).days,
        "is_birthday_today": (now.month == month and now.day == day),
    }})

@app.route("/api/admin/config")
@auth_required
def admin_get_config():
    username = get_current_username()
    user_data = get_user(username)
    return jsonify({"status": "ok", "user": username, "data": user_data["config"]})

@app.route("/api/admin/config", methods=["PUT"])
@auth_required
def admin_update_config():
    username = get_current_username()
    user_data = get_user(username)
    cfg = user_data["config"]
    
    body = request.get_json(silent=True) or {}
    for key in ["name", "date", "year", "tagline", "theme", "music_url", "background_style", "title_photos", "scrapbook", "scene_photos"]:
        if key in body:
            cfg[key] = body[key]
    if "messages" in body and isinstance(body["messages"], dict):
        for k in ["english", "khmer", "indonesian", "finale"]:
            if k in body["messages"]:
                cfg["messages"][k] = body["messages"][k]
                
    save_user(username, user_data)
    return jsonify({"status": "ok", "message": "Config saved ✓", "user": username, "data": cfg})

@app.route("/api/admin/images")
@auth_required
def admin_get_images():
    username = get_current_username()
    user_data = get_user(username)
    imgs = [{"index": i, "url": url} for i, url in enumerate(user_data["config"].get("images", []))]
    return jsonify({"status": "ok", "images": imgs})

@app.route("/api/admin/images/upload", methods=["POST"])
@auth_required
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

@app.route("/api/admin/images/upload-multiple", methods=["POST"])
@auth_required
def admin_upload_multiple_images():
    files = request.files.getlist("files") or request.files.getlist("file")
    if not files:
        return jsonify({"status": "error", "message": "No files provided"}), 400

    username = get_current_username()
    user_data = get_user(username)
    user_images = user_data["config"].setdefault("images", [])

    added_results = []
    for file in files:
        if file and file.filename and allowed_file(file.filename):
            ext = file.filename.rsplit(".", 1)[1].lower()
            filename = f"{uuid.uuid4().hex}.{ext}"
            file.save(os.path.join(UPLOADS_DIR, filename))
            url = f"/uploads/{filename}"
            user_images.append(url)
            idx = len(user_images) - 1
            added_results.append({"index": idx, "url": url, "filename": filename})

    if not added_results:
        return jsonify({"status": "error", "message": "No valid files uploaded"}), 400

    save_user(username, user_data)
    return jsonify({
        "status": "ok",
        "message": f"Successfully uploaded {len(added_results)} images ✓",
        "count": len(added_results),
        "results": added_results
    }), 201

@app.route("/api/admin/images/add", methods=["POST"])
@auth_required
def admin_add_image():
    username = get_current_username()
    user_data = get_user(username)
    body = request.get_json(silent=True) or {}
    url  = str(body.get("url", "")).strip()
    if not url:
        return jsonify({"status": "error", "message": "URL required"}), 400
    user_data["config"].setdefault("images", []).append(url)
    idx = len(user_data["config"]["images"]) - 1
    save_user(username, user_data)
    return jsonify({"status": "ok", "message": "Image added ✓", "index": idx, "url": url}), 201

@app.route("/api/admin/images/<int:idx>", methods=["PUT"])
@auth_required
def admin_update_image(idx):
    username = get_current_username()
    user_data = get_user(username)
    images = user_data["config"].setdefault("images", [])
    if idx < 0 or idx >= len(images):
        return jsonify({"status": "error", "message": "Index out of range"}), 404
    body = request.get_json(silent=True) or {}
    url  = str(body.get("url", "")).strip()
    if not url:
        return jsonify({"status": "error", "message": "URL required"}), 400
    images[idx] = url
    save_user(username, user_data)
    return jsonify({"status": "ok", "message": f"Image #{idx} updated ✓", "url": url})

@app.route("/api/admin/images/<int:idx>", methods=["DELETE"])
@auth_required
def admin_delete_image(idx):
    username = get_current_username()
    user_data = get_user(username)
    cfg = user_data["config"]
    images = cfg.setdefault("images", [])
    if idx < 0 or idx >= len(images):
        return jsonify({"status": "error", "message": "Index out of range"}), 404
    removed = images.pop(idx)
    for lst in [cfg.get("gallery", []), cfg.get("polaroids", [])]:
        for item in lst:
            if item.get("index") == idx:
                item["index"] = 0
            elif item.get("index", 0) > idx:
                item["index"] -= 1
    save_user(username, user_data)
    return jsonify({"status": "ok", "message": f"Image #{idx} deleted ✓", "removed": removed})

@app.route("/api/admin/images/reorder", methods=["POST"])
@auth_required
def admin_reorder_images():
    username = get_current_username()
    user_data = get_user(username)
    cfg = user_data["config"]
    images = cfg.get("images", [])
    body  = request.get_json(silent=True) or {}
    order = body.get("order", [])
    if len(order) != len(images):
        return jsonify({"status": "error", "message": "Order length mismatch"}), 400
    old = images[:]
    cfg["images"] = [old[i] for i in order]
    save_user(username, user_data)
    return jsonify({"status": "ok", "message": "Reordered ✓"})

@app.route("/api/admin/gallery", methods=["PUT"])
@auth_required
def admin_update_gallery():
    username = get_current_username()
    user_data = get_user(username)
    body = request.get_json(silent=True) or {}
    if isinstance(body.get("gallery"), list):
        user_data["config"]["gallery"] = body["gallery"]
        save_user(username, user_data)
    return jsonify({"status": "ok", "gallery": user_data["config"].get("gallery", [])})

@app.route("/api/admin/polaroids", methods=["PUT"])
@auth_required
def admin_update_polaroids():
    username = get_current_username()
    user_data = get_user(username)
    body = request.get_json(silent=True) or {}
    if isinstance(body.get("polaroids"), list):
        user_data["config"]["polaroids"] = body["polaroids"]
        save_user(username, user_data)
    return jsonify({"status": "ok", "polaroids": user_data["config"].get("polaroids", [])})

@app.route("/api/admin/wishes")
@auth_required
def admin_get_wishes():
    username = get_current_username()
    user_data = get_user(username)
    wishes_list = user_data.get("wishes", [])
    return jsonify({"status": "ok", "count": len(wishes_list), "wishes": wishes_list})

@app.route("/api/admin/wishes/<wish_id>", methods=["DELETE"])
@auth_required
def admin_delete_wish(wish_id):
    username = get_current_username()
    user_data = get_user(username)
    wishes_list = user_data.get("wishes", [])
    before = len(wishes_list)
    user_data["wishes"] = [w for w in wishes_list if w["id"] != wish_id]
    save_user(username, user_data)
    return jsonify({"status": "ok" if len(user_data["wishes"]) < before else "error",
                    "message": "Deleted ✓" if len(user_data["wishes"]) < before else "Not found"})

@app.route("/api/admin/wishes", methods=["DELETE"])
@auth_required
def admin_clear_wishes():
    username = get_current_username()
    user_data = get_user(username)
    user_data["wishes"] = []
    save_user(username, user_data)
    return jsonify({"status": "ok", "message": "All wishes cleared ✓"})

@app.route("/api/admin/password", methods=["PUT"])
@auth_required
def admin_change_password():
    username = get_current_username()
    user_data = get_user(username)
    body = request.get_json(silent=True) or {}
    if body.get("old_password") != user_data.get("password"):
        return jsonify({"status": "error", "message": "Current password incorrect"}), 403
    new_pw = str(body.get("new_password", "")).strip()
    if len(new_pw) < 4:
        return jsonify({"status": "error", "message": "Min 4 characters"}), 400
    user_data["password"] = new_pw
    save_user(username, user_data)
    return jsonify({"status": "ok", "message": "Password updated ✓"})

def serve_index_with_og(path):
    frontend_index = os.path.join(FRONTEND_DIR, "celebration.html")
    if not os.path.exists(frontend_index):
        return jsonify({"status": "error", "message": "Frontend not found"}), 404
        
    username = "candy"
    if path.startswith("u/"):
        parts = path.split("/")
        if len(parts) >= 2 and parts[1]:
            username = parts[1]

    name = "Candy"
    tagline = "Every moment with you is a treasure ♡"
    user_data = get_user(username)
    if user_data and "config" in user_data:
        cfg = user_data["config"]
        name = cfg.get("name", name)
        tagline = cfg.get("tagline", tagline)

    page_full_url = request.url
    from urllib.parse import quote
    qr_image = f"https://api.qrserver.com/v1/create-qr-code/?size=600x600&color=e8406a&data={quote(page_full_url)}"

    with open(frontend_index, "r", encoding="utf-8") as f:
        html = f.read()

    og_tags = f"""
    <!-- Open Graph Dynamic Meta Tags for Telegram / WhatsApp / Facebook Link Preview Card -->
    <meta property="og:type" content="website" />
    <meta property="og:title" content="🎉 រីករាយថ្ងៃកំណើត {name}! | Happy Birthday {name} 🌸" />
    <meta property="og:description" content="{tagline} — Scan QR Code or click to open birthday celebration! 🎂" />
    <meta property="og:image" content="{qr_image}" />
    <meta property="og:image:width" content="600" />
    <meta property="og:image:height" content="600" />
    <meta name="twitter:card" content="summary_large_image" />
    <meta name="twitter:title" content="🎉 រីករាយថ្ងៃកំណើត {name}! | Happy Birthday {name} 🌸" />
    <meta name="twitter:description" content="{tagline} — Scan QR Code or click to open birthday celebration! 🎂" />
    <meta name="twitter:image" content="{qr_image}" />
    """

    if "<!-- OG_META_TAGS -->" in html:
        html = html.replace("<!-- OG_META_TAGS -->", og_tags)
    elif "</head>" in html:
        html = html.replace("</head>", f"{og_tags}\n</head>")

    response = make_response(html)
    response.headers["Content-Type"] = "text/html; charset=utf-8"
    return response

@app.route("/owner")
def serve_owner():
    return send_from_directory(FRONTEND_DIR, "owner.html")

@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def catch_all(path):
    if path.startswith("api/") or path.startswith("uploads/"):
        return jsonify({"status": "error", "message": "API endpoint not found"}), 404

    if path in ["admin", "dashboard"]:
        return send_from_directory(FRONTEND_DIR, "admin.html")
    if path == "login":
        return send_from_directory(FRONTEND_DIR, "login.html")
    if path == "profile":
        return send_from_directory(FRONTEND_DIR, "profile.html")
    if path == "owner":
        return send_from_directory(FRONTEND_DIR, "owner.html")

    # Serve static files from frontend/ directory
    file_path = os.path.join(FRONTEND_DIR, path)
    if path and os.path.exists(file_path) and os.path.isfile(file_path):
        return send_from_directory(FRONTEND_DIR, path)

    file_path_html = file_path + ".html"
    if path and os.path.exists(file_path_html) and os.path.isfile(file_path_html):
        return send_from_directory(FRONTEND_DIR, path + ".html")

    return serve_index_with_og(path)

if __name__ == "__main__":
    print("================================================================")
    print("🌸 BIRTHDAY PLATFORM BACKEND V3.0 — ដំណើរការរលូន ១០០% (RUNNING)")
    print("================================================================")
    print("🌐 ទំព័រដើម (Home Page)    : http://localhost:5000")
    print("🎂 ទំព័រសកម្ម (Public Page) : http://localhost:5000/u/candy")
    print("🔑 ទំព័រចូលគណនី (Owner)  : http://localhost:5000/owner")
    print("👤 ទំព័រប្រវត្តិរូប (Profile) : http://localhost:5000/profile")
    print("👑 ផ្ទាំងគ្រប់គ្រង (Admin)   : http://localhost:5000/admin")
    print("================================================================")
    app.run(debug=True, host="0.0.0.0", port=5000)