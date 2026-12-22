"""Local posting tracker; stores status and posting metadata, never candidate answers."""
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import re
import os
import sqlite3
from urllib.parse import urlsplit

DEFAULT_DB = Path(os.environ["JOBPILOT_TRACKER_DB"]).expanduser() if os.getenv("JOBPILOT_TRACKER_DB") else Path(__file__).resolve().parent / "private" / "tracker.sqlite3"
STATES = {"saved","needs_review","draft_ready","submitted_manually"}

def clean_posting(data):
    if not isinstance(data,dict):
        raise ValueError("Posting must be an object.")
    board, job_id = data.get("board"),data.get("id")
    if not isinstance(board,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",board):
        raise ValueError("Invalid employer board.")
    if type(job_id) is not int or not 1 <= job_id < 2**63:
        raise ValueError("Invalid employer posting ID.")
    title, url = data.get("title",""),data.get("url","")
    if not isinstance(title,str) or not title.strip() or len(title)>240:
        raise ValueError("A posting title is required.")
    if not isinstance(url,str) or not url or len(url)>1400:
        raise ValueError("A posting URL is required.")
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("The posting URL must be HTTPS.")
    return "greenhouse",board.casefold(),job_id,title.strip(),url

def open_db(path):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    try:
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError:
        pass
    else:
        os.close(fd)
    conn=sqlite3.connect(path,timeout=5)
    conn.row_factory=sqlite3.Row
    return conn

def ensure_table(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS tracked_posts(
            provider TEXT NOT NULL, board TEXT NOT NULL, job_id INTEGER NOT NULL,
            title TEXT NOT NULL, url TEXT NOT NULL, status TEXT NOT NULL, updated_at TEXT NOT NULL,
            PRIMARY KEY(provider,board,job_id))""")

def track(data, path=DEFAULT_DB):
    fields=clean_posting(data)
    status=data.get("status")
    if not isinstance(status,str) or status not in STATES:
        raise ValueError("Unknown tracker status.")
    if status=="submitted_manually" and data.get("confirmed_manual") is not True:
        raise ValueError("Confirm that you already submitted outside JobPilot.")
    now=datetime.now(timezone.utc).isoformat(timespec="seconds")
    with closing(open_db(path)) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        ensure_table(conn)
        old=conn.execute("SELECT * FROM tracked_posts WHERE provider=? AND board=? AND job_id=?",fields[:3]).fetchone()
        if old is not None and (old["status"]=="submitted_manually" or status==old["status"]
                                or status=="saved"):
            return {"posting":dict(old),"already_tracked":True,"changed":False,"sent":False}
        conn.execute("""INSERT INTO tracked_posts(provider,board,job_id,title,url,status,updated_at)
        VALUES(?,?,?,?,?,?,?) ON CONFLICT(provider,board,job_id) DO UPDATE SET
        title=excluded.title,url=excluded.url,status=excluded.status,updated_at=excluded.updated_at""",
                     (*fields,status,now))
        row=conn.execute("SELECT * FROM tracked_posts WHERE provider=? AND board=? AND job_id=?",fields[:3]).fetchone()
        return {"posting":dict(row),"already_tracked":old is not None,"changed":True,"sent":False}

def list_posts(path=DEFAULT_DB):
    if not Path(path).exists():
        return []
    with closing(open_db(path)) as conn, conn:
        ensure_table(conn)
        return [dict(x) for x in conn.execute("SELECT * FROM tracked_posts ORDER BY updated_at DESC,job_id DESC LIMIT 200")]


def submitted_keys(path=DEFAULT_DB):
    """Use all confirmed submissions, independent of the display page."""
    if not Path(path).exists():
        return set()
    with closing(open_db(path)) as conn, conn:
        ensure_table(conn)
        return {(row["board"], row["job_id"]) for row in conn.execute(
            "SELECT board,job_id FROM tracked_posts WHERE provider=? AND status=?",
            ("greenhouse","submitted_manually"))}
