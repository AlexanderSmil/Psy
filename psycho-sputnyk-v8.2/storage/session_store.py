from __future__ import annotations
import json,sqlite3
from dataclasses import asdict
from pathlib import Path
from core.models import AppState, Session
class SessionStore:
    def __init__(self,db_path:Path):
        self.conn=sqlite3.connect(str(db_path),check_same_thread=False); self.conn.execute('CREATE TABLE IF NOT EXISTS sessions(session_id TEXT PRIMARY KEY,user_id TEXT,payload TEXT NOT NULL)'); self.conn.commit()
    def save(self,s:Session):
        p=asdict(s); p['state']=s.state.value
        self.conn.execute('INSERT INTO sessions VALUES(?,?,?) ON CONFLICT(session_id) DO UPDATE SET user_id=excluded.user_id,payload=excluded.payload',(s.session_id,s.user_id,json.dumps(p,ensure_ascii=False))); self.conn.commit()
    def load(self,sid):
        row=self.conn.execute('SELECT payload FROM sessions WHERE session_id=?',(sid,)).fetchone()
        if not row:return None
        p=json.loads(row[0]); p['state']=AppState(p['state']); return Session(**p)
