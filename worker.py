"""Local Telegram intake. Python 3.10+, no third-party dependencies."""
import os, json, sqlite3, hashlib, time, urllib.request
from datetime import datetime, timezone

def main():
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    owner = int(os.environ["TELEGRAM_OWNER_ID"])
    db = sqlite3.connect("relay.sqlite")
    db.execute("CREATE TABLE IF NOT EXISTS inbox (id TEXT PRIMARY KEY, kind TEXT, body TEXT, created TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS cursor (id INTEGER PRIMARY KEY, offset INTEGER)")
    db.commit()
    def api(method, payload):
        req = urllib.request.Request("https://api.telegram.org/bot"+token+"/"+method, data=json.dumps(payload).encode(), headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req, timeout=40) as response:
            result = json.load(response)
        if not result.get("ok"): raise RuntimeError("API error")
        return result["result"]
    while True:
        try:
            row = db.execute("SELECT offset FROM cursor WHERE id=1").fetchone()
            for u in api("getUpdates", {"offset":row[0] if row else 0,"timeout":25,"allowed_updates":["message"]}):
                m = u.get("message", {})
                if m.get("from", {}).get("id")==owner and m.get("chat", {}).get("type")=="private":
                    command, _, body = m.get("text","").partition(" ")
                    body = body.strip()
                    if command in ("/job","/resource") and 0<len(body)<=12000:
                        kind = command[1:]
                        ident = hashlib.sha256((kind+":"+ " ".join(body.lower().split())).encode()).hexdigest()
                        cur = db.execute("INSERT OR IGNORE INTO inbox VALUES (?,?,?,?)",(ident,kind,body,datetime.now(timezone.utc).isoformat()))
                        db.commit()
                        reply = "Saved for manual review." if cur.rowcount else "Already saved."
                    else:
                        reply = "Use /job description or /resource official offer URL."
                    api("sendMessage",{"chat_id":owner,"text":reply})
                db.execute("INSERT OR REPLACE INTO cursor VALUES (1,?)",(u["update_id"]+1,))
                db.commit()
        except (OSError, ValueError, RuntimeError):
            print("Polling failed; retrying in 30 seconds.", flush=True)
            time.sleep(30)
if __name__ == "__main__":
    main()
