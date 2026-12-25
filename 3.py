import hmac, json, os, threading, time, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler
TOKEN = os.environ["BOT_TOKEN"]      # токен бота хранится только на сервере
CHAT = os.environ["CHAT_ID"]
ROOT = os.path.dirname(os.path.abspath(__file__))
FILES = {"/": ("index.html", "text/html"), "/index.html": ("index.html", "text/html"),
         "/style.css": ("style.css", "text/css"), "/app.js": ("app.js", "text/javascript")}
ADMIN = os.environ["ADMIN_PASSWORD"]
DATA = os.path.join(os.environ.get("DATA_DIR", ROOT), "data.json")
lock = threading.Lock()
hits = {}

def store(d):
    with open(DATA + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(DATA + ".tmp", DATA)

class H(BaseHTTPRequestHandler):
    def reply(self, code, body=b"", kind="text/plain"):
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/data":
            if not os.path.exists(DATA):
                return self.reply(404)
            with open(DATA, "rb") as f:
                return self.reply(200, f.read(), "application/json")
        item = FILES.get(self.path.split("?")[0])
        if not item:
            return self.reply(404)
        with open(os.path.join(ROOT, item[0]), "rb") as f:
            self.reply(200, f.read(), item[1])

    def do_POST(self):
        if self.path in ("/login", "/data"):
            return self.admin()
        if self.path != "/order":
            return self.reply(404)
        ip, now = self.client_address[0], time.time()
        hits[ip] = [t for t in hits.get(ip, []) if now - t < 60]
        if len(hits[ip]) >= 10:
            return self.reply(429)
        hits[ip].append(now)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 20000:
                return self.reply(413)
            body = json.loads(self.rfile.read(size))
            text = str(body["text"])[:3500]
            data = urllib.parse.urlencode({"chat_id": CHAT, "text": "🔔 Новый заказ\n" + text}).encode()
            urllib.request.urlopen(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data, timeout=10)
        except Exception as e:
            print("Ошибка отправки:", type(e).__name__)
            return self.reply(502)
        try:  # списываем остатки
            with lock:
                with open(DATA, encoding="utf-8") as f:
                    d = json.load(f)
                sold = {str(i): max(0, int(n)) for i, n in body.get("items", [])}
                for x in d["p"]:
                    x["stock"] = max(0, x["stock"] - sold.get(str(x["id"]), 0))
                store(d)
        except Exception as e:
            print("Остатки не обновлены:", type(e).__name__)
        self.reply(200, b"ok")

    def admin(self):
        ip, now = self.client_address[0] + "a", time.time()
        hits[ip] = [t for t in hits.get(ip, []) if now - t < 60]
        given = urllib.parse.unquote(self.headers.get("X-Password", ""))
        if len(hits[ip]) >= 10:
            return self.reply(429)
        if not hmac.compare_digest(given.encode(), ADMIN.encode()):
            hits[ip].append(now)
            return self.reply(403)
        if self.path == "/data":
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 8_000_000:
                return self.reply(413)
            d = json.loads(self.rfile.read(size))
            with lock:
                store({"p": d["p"], "cfg": d["cfg"]})
        self.reply(200, b"ok")
