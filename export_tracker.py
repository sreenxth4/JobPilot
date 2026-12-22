"""Export posting metadata from a local JobPilot tracker without modifying it.

Run: python export_tracker.py --db PATH --out PATH
The resulting JSON is private; import only into your own JobPilot workspace.
"""
import argparse
from contextlib import closing
from datetime import datetime
import json
import os
from pathlib import Path
import re
import sqlite3

from tracker import DEFAULT_DB, STATES

def snapshot(path):
    path = Path(path).resolve(strict=True)
    uri = path.as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=5)) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT provider,board,job_id,title,status,updated_at FROM tracked_posts ORDER BY provider,board,job_id").fetchall()
    output=[]
    for r in rows:
        provider,board,ident,title,status,updated=(r[k] for k in ("provider","board","job_id","title","status","updated_at"))
        if provider!="greenhouse" or not isinstance(board,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",board):
            raise ValueError("Unrecognized posting provider or board. Source left unchanged.")
        if type(ident) is not int or not 1<=ident<=2**53-1 or not isinstance(title,str) or not title.strip() or len(title)>240 or any(c in title for c in "\r\n") or status not in STATES:
            raise ValueError("Invalid posting metadata. Source left unchanged.")
        date=datetime.fromisoformat(updated.replace("Z","+00:00"))
        if date.tzinfo is None:
            raise ValueError("Posting date requires an explicit time zone.")
        board=board.lower()
        output.append(dict(provider=provider,board=board,id=ident,title=title.strip(),status=status,updated_at=updated))
    keys={(r["board"],r["id"]) for r in output}
    if len(keys)!=len(output):raise ValueError("Duplicate posting identity. Source left unchanged.")
    return {"format":"jobpilot-tracker-v1","count":len(output),"postings":output}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",type=Path,default=DEFAULT_DB)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    data=snapshot(args.db)
    # Never overwrite an existing export or database.
    fd=os.open(args.out,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as stream:
        json.dump(data,stream,ensure_ascii=False)
    print(f"Exported {data['count']} posting records. Keep this file private.")

if __name__=="__main__":main()
