"""Optional MLX-based NER for detecting names, companies, and locations."""

import json
import re

from regex_rules import Detection

MLX_AVAILABLE = False
_model = None
_tokenizer = None

_mlx_generate = None
_mlx_load = None

try:
    from mlx_lm import generate as _mlx_generate, load as _mlx_load
    MLX_AVAILABLE = True
except ImportError:
    try:
        from mlx.lm import generate as _mlx_generate, load as _mlx_load
        MLX_AVAILABLE = True
    except ImportError:
        pass

MODEL_NAME = "mlx-community/Qwen3-1.7B-4bit"

NER_SYSTEM = """\
Du bist ein NER-System. Du antwortest NUR mit einem JSON-Array. Kein anderer Text."""

NER_USER = """\
Extrahiere ALLE benannten Entitäten aus diesem deutschen Text.

Typen:
- PERSON: Vor- und Nachname oder nur Vorname oder Nachname (ohne "Herr"/"Frau"/"Dr."), z.B. "Max Müller", "Max", "Müller"
- COMPANY: Firmen, Organisationen, Hochschulen, z.B. "Technische Universität München"
- LOCATION: Städte, Länder, Regionen, z.B. "Berlin"

Antwortformat: [{{"text": "...", "type": "..."}}]

Text:
{text}"""

CHUNK_SIZE = 4000
CHUNK_OVERLAP = 500


def _ensure_available():
    if not MLX_AVAILABLE:
        raise ImportError(
            "mlx-lm ist nicht installiert. Installieren mit: pip install mlx-lm"
        )


def _load_model():
    global _model, _tokenizer
    if _model is not None:
        return _model, _tokenizer
    _ensure_available()
    _model, _tokenizer = _mlx_load(MODEL_NAME)
    return _model, _tokenizer


def _parse_response(response: str) -> list[dict]:
    """Extract JSON array from model response, robust to thinking blocks and code fences."""
    # Strip Qwen3 thinking blocks
    response = re.sub(r"<think>.*?</think>", "", response, flags=re.DOTALL)
    # Strip markdown code fences
    code_block = re.search(r"```(?:json)?\s*(\[.*?])\s*```", response, flags=re.DOTALL)
    if code_block:
        try:
            return json.loads(code_block.group(1))
        except json.JSONDecodeError:
            pass
    # Fallback: find first [ and last ]
    start = response.find("[")
    end = response.rfind("]")
    if start == -1 or end == -1 or end <= start:
        return []
    try:
        return json.loads(response[start : end + 1])
    except json.JSONDecodeError:
        return []


def _find_spans(text: str, entities: list[dict]) -> list[Detection]:
    """Locate each entity's position(s) in the original text."""
    detections = []
    for ent in entities:
        ent_text = ent.get("text", "")
        ent_type = ent.get("type", "")
        if not ent_text or ent_type not in ("PERSON", "COMPANY", "LOCATION"):
            continue
        start = 0
        while True:
            idx = text.find(ent_text, start)
            if idx == -1:
                break
            detections.append(
                Detection(start=idx, end=idx + len(ent_text), entity_type=ent_type, value=ent_text)
            )
            start = idx + len(ent_text)
    return detections


def extract_entities(text: str) -> list[Detection]:
    """Run NER on a single text chunk."""
    _ensure_available()
    model, tokenizer = _load_model()
    messages = [
        {"role": "system", "content": NER_SYSTEM},
        {"role": "user", "content": NER_USER.format(text=text)},
    ]
    prompt = tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True,
    )
    response = _mlx_generate(model, tokenizer, prompt=prompt, max_tokens=512)
    entities = _parse_response(response)
    return _find_spans(text, entities)


def _deduplicate(detections: list[Detection]) -> list[Detection]:
    """Remove duplicate detections (same span)."""
    seen = set()
    result = []
    for det in detections:
        key = (det.start, det.end, det.entity_type)
        if key not in seen:
            seen.add(key)
            result.append(det)
    return result


def extract_entities_chunked(text: str) -> list[Detection]:
    """Run NER with chunking for long texts."""
    if len(text) <= CHUNK_SIZE:
        return extract_entities(text)
    detections = []
    offset = 0
    while offset < len(text):
        chunk = text[offset : offset + CHUNK_SIZE]
        chunk_dets = extract_entities(chunk)
        for det in chunk_dets:
            det.start += offset
            det.end += offset
        detections.extend(chunk_dets)
        offset += CHUNK_SIZE - CHUNK_OVERLAP
    return _deduplicate(detections)
