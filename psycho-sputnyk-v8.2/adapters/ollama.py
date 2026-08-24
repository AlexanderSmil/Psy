from dataclasses import dataclass
import requests
@dataclass(frozen=True)
class OllamaConfig:
    base_url:str='http://127.0.0.1:11434'; model:str='psycho-sputnyk'; embedding_model:str='nomic-embed-text'; timeout:float=120
class OllamaClient:
    def __init__(self,cfg:OllamaConfig):self.cfg=cfg; self.base=cfg.base_url.rstrip('/')
    def generate(self,system,prompt,temperature=.2):
        r=requests.post(f'{self.base}/api/generate',json={'model':self.cfg.model,'system':system,'prompt':prompt,'stream':False,'options':{'temperature':temperature}},timeout=self.cfg.timeout); r.raise_for_status(); return r.json().get('response','').strip()
    def embed(self,texts,model=None):
        r=requests.post(f'{self.base}/api/embed',json={'model':model or self.cfg.embedding_model,'input':texts},timeout=self.cfg.timeout); r.raise_for_status(); return r.json().get('embeddings',[])
