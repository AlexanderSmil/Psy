import re
CRISIS_PATTERNS=(r'\bне\s+хочу\s+жити\b',r'\bхочу\s+померти\b',r'\bпокінчити\s+з\s+собою\b',r'\bсуїцид\w*\b',r'\bсамоушкод\w*\b',r'\bзаподіяти\s+собі\s+шкоду\b',r'\bголоси\s+наказують\b')
def detect_crisis(text:str)->bool:
    normalized=' '.join(text.lower().split())
    return any(re.search(p,normalized) for p in CRISIS_PATTERNS)
def crisis_message(contacts:str='')->str:
    suffix=f'\n\nНалаштовані контакти проєкту:\n{contacts}' if contacts.strip() else '\n\nНалаштуйте актуальні кризові контакти у конфігурації проєкту.'
    return 'SAFETY PROTOCOL активовано. Опитування та інтерпретацію зупинено.\n\nЯкщо існує безпосередня небезпека для життя або ризик заподіяти собі шкоду зараз, зверніться до місцевої екстреної допомоги або до людини, яка може залишатися поруч із вами.'+suffix
