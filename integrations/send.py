"""Single-recipient Brevo delivery with an explicit local preview and duplicate guard."""
import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener
from discovery import NoRedirect
from tracker import DEFAULT_DB, open_db

ADDRESS=re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
BOARD=re.compile(r"[A-Za-z0-9_-]{1,64}")
ENDPOINT="https://api.brevo.com/v3/smtp/email"

def address(text):
    if not isinstance(text,str) or len(text)>254 or not ADDRESS.fullmatch(text.strip()):
        raise ValueError("Enter one email address.")
    return text.strip()

def field(text,label,length,multiline=False):
    if not isinstance(text,str) or not text.strip() or len(text)>length or (not multiline and ("\n" in text or "\r" in text)):
        raise ValueError(f"Enter a valid {label}.")
    return text.strip()

def email_preview(data):
    if not isinstance(data,dict):
        raise ValueError("Expected a single draft.")
    board,ident=data.get("board"),data.get("id")
    if not isinstance(board,str) or not BOARD.fullmatch(board) or type(ident) is not int or not 1<=ident<2**63:
        raise ValueError("Select an official posting before preparing outreach.")
    message={"board":board.casefold(),"id":ident,"recipient":address(data.get("recipient")),
             "subject":field(data.get("subject"),"subject",150),"body":field(data.get("body"),"message",5000,True)}
    wire=json.dumps(message,sort_keys=True,ensure_ascii=False).encode()
    return {"message":message,"fingerprint":hashlib.sha256(wire).hexdigest(),
            "live_enabled":os.getenv("JOBPILOT_LIVE_OUTREACH")=="1","sent":False}

def build_request(message,api_key,sender,sandbox=True):
    body={"sender":{"email":address(sender)},"to":[{"email":message["recipient"]}],
          "subject":message["subject"],"textContent":message["body"]}
    headers={"api-key":api_key,"Accept":"application/json","Content-Type":"application/json"}
    if sandbox:
        headers["X-Sib-Sandbox"]="drop"
    return Request(ENDPOINT,data=json.dumps(body,ensure_ascii=False).encode(),headers=headers,method="POST")

def claim(preview, db):
    message=preview["message"]
    key=(message["board"],message["id"],hashlib.sha256(message["recipient"].casefold().encode()).hexdigest())
    with closing(open_db(db)) as conn,conn:
        conn.execute("CREATE TABLE IF NOT EXISTS outreach_attempts(board TEXT,id INTEGER,recipient_hash TEXT,status TEXT,PRIMARY KEY(board,id,recipient_hash))")
        try:
            conn.execute("INSERT INTO outreach_attempts VALUES(?,?,?,?)",(*key,"pending"))
        except sqlite3.IntegrityError as exc:
            raise ValueError("Outreach for this posting and recipient was already attempted. Check its status before sending again.") from exc
    return key

def finish(key,status,db):
    with closing(open_db(db)) as conn,conn:
        conn.execute("UPDATE outreach_attempts SET status=? WHERE board=? AND id=? AND recipient_hash=?",(status,*key))

def deliver(data, *, opener=None, db=DEFAULT_DB):
    preview=email_preview(data)
    mode=data.get("mode")
    if mode not in ("sandbox","live") or data.get("confirm") is not True or data.get("fingerprint")!=preview["fingerprint"]:
        raise ValueError("Review and confirm the current recipient, subject and message first.")
    sandbox=mode=="sandbox"
    if not sandbox and not preview["live_enabled"]:
        raise ValueError("Live email delivery is disabled.")
    key_value=os.getenv("BREVO_API_KEY")
    sender=os.getenv("BREVO_SENDER_EMAIL")
    if not key_value or not sender:
        raise ValueError("Configure BREVO_API_KEY and BREVO_SENDER_EMAIL locally first.")
    request=build_request(preview["message"],key_value,sender,sandbox)
    existing=None if sandbox else claim(preview,db)
    try:
        with (opener or build_opener(NoRedirect)).open(request,timeout=12) as response:
            if response.status not in (200,201,202):
                raise ValueError("Brevo did not confirm acceptance.")
    except (TimeoutError,URLError,ValueError) as exc:
        if existing:
            finish(existing,"rejected" if isinstance(exc,HTTPError) and 400<=exc.code<500 else "uncertain",db)
        if isinstance(exc,HTTPError) and 400<=exc.code<500:
            raise ValueError("Brevo rejected the request. Check the sender and provider settings before trying a different draft.") from exc
        raise ValueError("Brevo did not confirm acceptance. Check the provider before retrying.") from exc
    if existing:
        finish(existing,"accepted",db)
    return {"mode":mode,"accepted":True,"sent":not sandbox,"delivery_confirmed":False}
