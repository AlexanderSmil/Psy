# psycho-sputnyk v8.1

Unified Core Engine + Hybrid RAG + shared State Machine for Streamlit, Telegram and Ollama.

## Rules
- LLM never calculates scores or decides crisis state.
- State machine is deterministic.
- Knowledge and user memory are separate.
- Real project files are loaded from `knowledge/` and `data/`; no official YSQ content is embedded.
- Screening is psychoeducational, not diagnostic.

## Real knowledge
Copy the existing project files into `knowledge/`:
`questionnaire-r.md`, `act-flexibility.md`, `modes.md`, `18-schemas.md`, `emotional-states.md`, `integrations.md`, `report-template.md`.

## Run
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -v
streamlit run interfaces/streamlit/app.py
```

Index knowledge with `python -m core.cli index` after adding a CLI implementation, or call `HybridKnowledgeBase.rebuild()` from an integration script.

## Hybrid RAG
SQLite FTS5/BM25 + TF-IDF cosine + weighted fusion. The contract is isolated so an Ollama embedding provider can replace TF-IDF without changing the UI/Core Engine.
