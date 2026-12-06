import re
import unicodedata

def normalize_text(text: str) -> str:
    text = unicodedata.normalize('NFKC', str(text)).casefold()
    text = re.sub(r'\s+', ' ', text).strip()
    text = re.sub(r'([?!])\1+', r'\1', text)
    return text
