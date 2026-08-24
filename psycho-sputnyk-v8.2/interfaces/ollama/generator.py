from adapters.ollama import OllamaClient,OllamaConfig
SYSTEM='''You are the wording layer of Psycho-Sputnyk. Deterministic engine output is authoritative for state, safety and scores. Never calculate or alter scores, never decide crisis state, never invent facts, and never diagnose. Retrieved knowledge is reference context, not proof about the user. Distinguish observation, hypothesis and suggestion.'''
def generate(report,context='',base_url='http://127.0.0.1:11434',model='psycho-sputnyk'):
    prompt=f'Deterministic report:\n{report}\n\nKnowledge context:\n{context or "(none)"}\n\nWrite concise psychoeducation without adding facts.'
    return OllamaClient(OllamaConfig(base_url=base_url,model=model)).generate(SYSTEM,prompt)
