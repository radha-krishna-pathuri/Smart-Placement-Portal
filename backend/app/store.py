import json, os, sqlite3
from datetime import datetime, timezone
from uuid import uuid4
from threading import RLock
from pathlib import Path

_lock = RLock()
DB_PATH = Path(os.getenv("DATABASE_PATH", Path(__file__).resolve().parents[1] / "smart_placement.db"))

SEED_JOBS = [
 {"id":"job-python-01","title":"Python Backend Intern","company":"Northstar Labs","location":"Hyderabad / Hybrid","type":"Internship","description":"Build APIs with Python and FastAPI. Work with SQL databases, testing and REST integrations.","technical_skills":["Python","FastAPI","SQL","REST APIs","Git"],"soft_skills":["Communication","Problem solving"],"min_cgpa":7.0,"eligible_degrees":["B.Tech","B.E."],"eligible_branches":["CSE","IT","AI & DS"],"graduation_years":[2026,2027],"max_backlogs":0,"min_experience":0,"salary":"₹20,000/month","vacancies":3,"deadline":"2027-01-31","status":"published","created_at":datetime.now(timezone.utc).isoformat()},
 {"id":"job-data-02","title":"Junior Data Analyst","company":"BluePeak Analytics","location":"Remote","type":"Full-time","description":"Analyze business data, write SQL and communicate insights using dashboards.","technical_skills":["SQL","Python","Excel","Data visualization"],"soft_skills":["Communication","Critical thinking"],"min_cgpa":6.5,"eligible_degrees":["B.Tech","B.Sc","B.E."],"eligible_branches":["CSE","IT","ECE"],"graduation_years":[2026],"max_backlogs":1,"min_experience":0,"salary":"₹5–7 LPA","vacancies":2,"deadline":"2027-02-15","status":"published","created_at":datetime.now(timezone.utc).isoformat()}
]
COLLECTIONS=("jobs","applications","assessments","notifications")

def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con=sqlite3.connect(DB_PATH)
    con.row_factory=sqlite3.Row
    return con

def init_db():
    with _connect() as con:
        con.execute("CREATE TABLE IF NOT EXISTS records (collection TEXT NOT NULL, id TEXT NOT NULL, data TEXT NOT NULL, PRIMARY KEY(collection,id))")
        con.execute("CREATE TABLE IF NOT EXISTS users (uid TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL, role TEXT NOT NULL, password_hash TEXT NOT NULL, created_at TEXT NOT NULL)")
        count=con.execute("SELECT COUNT(*) FROM records WHERE collection='jobs'").fetchone()[0]
        if count==0:
            for job in SEED_JOBS:
                con.execute("INSERT INTO records(collection,id,data) VALUES(?,?,?)",("jobs",job["id"],json.dumps(job,ensure_ascii=False)))

def all_items(collection):
    init_db()
    with _lock, _connect() as con:
        rows=con.execute("SELECT data FROM records WHERE collection=? ORDER BY rowid",(collection,)).fetchall()
        return [json.loads(r["data"]) for r in rows]

def get_item(collection,item_id):
    init_db()
    with _lock, _connect() as con:
        row=con.execute("SELECT data FROM records WHERE collection=? AND id=?",(collection,item_id)).fetchone()
        return json.loads(row["data"]) if row else None

def add_item(collection,item):
    init_db()
    item=dict(item); item.setdefault("id",str(uuid4())); item.setdefault("created_at",datetime.now(timezone.utc).isoformat())
    with _lock, _connect() as con:
        con.execute("INSERT INTO records(collection,id,data) VALUES(?,?,?)",(collection,item["id"],json.dumps(item,ensure_ascii=False)))
    return item

def update_item(collection,item_id,updates):
    item=get_item(collection,item_id)
    if not item: return None
    item.update(updates)
    with _lock, _connect() as con:
        con.execute("UPDATE records SET data=? WHERE collection=? AND id=?",(json.dumps(item,ensure_ascii=False),collection,item_id))
    return item

def already_applied(job_id,student_id):
    return any(a["job_id"]==job_id and a["student_id"]==student_id for a in all_items("applications"))

def create_user(email,name,role,password_hash):
    init_db()
    uid=str(uuid4()); now=datetime.now(timezone.utc).isoformat()
    try:
        with _lock, _connect() as con:
            con.execute("INSERT INTO users(uid,email,name,role,password_hash,created_at) VALUES(?,?,?,?,?,?)",(uid,email.lower(),name,role,password_hash,now))
    except sqlite3.IntegrityError:
        return None
    return {"uid":uid,"email":email.lower(),"name":name,"role":role,"created_at":now}

def get_user_by_email(email):
    init_db()
    with _lock, _connect() as con:
        row=con.execute("SELECT * FROM users WHERE email=?",(email.lower(),)).fetchone()
        return dict(row) if row else None
