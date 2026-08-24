from pathlib import Path
from .knowledge import HybridKnowledgeBase

def main():
 root=Path(__file__).resolve().parents[1]; kb=HybridKnowledgeBase(root/'data/psycho_sputnyk.sqlite3',root/'knowledge'); print('Indexed:',kb.rebuild())
if __name__=='__main__':main()
