from pathlib import Path
import joblib
from preprocessing import normalize_text

MODEL = joblib.load(Path(__file__).with_name('intent_classifier.joblib'))

def predict_intent(text: str) -> dict:
    if not isinstance(text, str) or not text.strip():
        raise ValueError('text must be a non-empty string')
    clean = normalize_text(text)
    probs = MODEL.predict_proba([clean])[0]
    idx = int(probs.argmax())
    return {'intent': str(MODEL.classes_[idx]), 'confidence': float(probs[idx])}
