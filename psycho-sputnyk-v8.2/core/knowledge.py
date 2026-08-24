from __future__ import annotations
import hashlib,re,sqlite3
from pathlib import Path
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from .models import KnowledgeChunk

class HybridKnowledgeBase:
    '''Local FTS5/BM25 + TF-IDF hybrid retrieval. Optional Ollama embeddings can replace TF-IDF later.'''
    def __init__(self,db_path:Path,source_dir:Path,lexical_weight=.55,semantic_weight=.45):
        if abs(lexical_weight+semantic_weight-1)>1e-9: raise ValueError('RAG weights must sum to 1')
        self.db_path=db_path; self.source_dir=source_dir; self.lw=lexical_weight; self.sw=semantic_weight
        self.conn=sqlite3.connect(str(db_path),check_same_thread=False); self.conn.execute('CREATE TABLE IF NOT EXISTS documents(chunk_id TEXT PRIMARY KEY,source TEXT,title TEXT,text TEXT,tags TEXT,checksum TEXT)')
        try:self.conn.execute('CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(chunk_id UNINDEXED,title,text,tags)')
        except sqlite3.OperationalError:pass
        self.conn.commit(); self.vectorizer=None; self.matrix=None; self.ids=[]
    def rebuild(self):
        self.conn.execute('DELETE FROM documents')
        try:self.conn.execute('DELETE FROM documents_fts')
        except sqlite3.OperationalError:pass
        texts=[]; ids=[]; count=0
        for p in sorted(self.source_dir.rglob('*')):
            if p.suffix.lower() not in {'.md','.txt','.json'}: continue
            raw=p.read_text(encoding='utf-8',errors='replace')
            for i,chunk in enumerate(self._chunk(raw)):
                cid=hashlib.sha256(f'{p.resolve()}:{i}'.encode()).hexdigest()[:24]; title=self._title(p,chunk); tags=p.stem
                self.conn.execute('INSERT INTO documents VALUES(?,?,?,?,?,?)',(cid,str(p),title,chunk,tags,hashlib.sha256(chunk.encode()).hexdigest()))
                try:self.conn.execute('INSERT INTO documents_fts VALUES(?,?,?,?)',(cid,title,chunk,tags))
                except sqlite3.OperationalError:pass
                ids.append(cid); texts.append(title+'\n'+tags+'\n'+chunk); count+=1
        self.conn.commit(); self.ids=ids
        if texts:
            self.vectorizer=TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True); self.matrix=self.vectorizer.fit_transform(texts)
        else:self.vectorizer=None; self.matrix=None
        return count
    @staticmethod
    def _chunk(text,size=1600,overlap=250):
        text=re.sub(r'\n{3,}','\n\n',text).strip()
        for start in range(0,max(len(text),1),max(size-overlap,1)):
            chunk=text[start:start+size]
            if chunk: yield chunk
            if start+size>=len(text): break
    @staticmethod
    def _title(p,chunk):
        return next((x.lstrip('# ').strip() for x in chunk.splitlines() if x.startswith('#')),p.stem)
    def search(self,query,limit=6):
        if not query.strip(): return []
        lex={}
        try:
            q=' AND '.join(f'"{x}"' for x in re.findall(r'[\wА-Яа-яІіЇїЄєҐґ-]+',query.lower())[:12])
            rows=self.conn.execute('SELECT chunk_id FROM documents_fts WHERE documents_fts MATCH ? LIMIT ?', (q,limit*3)).fetchall()
            n=len(rows); lex={r[0]:1-i/max(n,1) for i,r in enumerate(rows)}
        except sqlite3.OperationalError: pass
        sem={}
        if self.vectorizer is not None and self.matrix is not None:
            sims=cosine_similarity(self.vectorizer.transform([query]),self.matrix).ravel(); sem={cid:float(v) for cid,v in zip(self.ids,sims) if v>0}
        ids=set(lex)|set(sem); rows={r[0]:r for r in self.conn.execute('SELECT chunk_id,source,title,text,tags FROM documents').fetchall()}
        out=[]
        for cid in ids:
            l=lex.get(cid,0); s=sem.get(cid,0); row=rows[cid]
            out.append(KnowledgeChunk(cid,row[1],row[2],row[3],l,s,self.lw*l+self.sw*s))
        return sorted(out,key=lambda x:x.hybrid_score,reverse=True)[:limit]
