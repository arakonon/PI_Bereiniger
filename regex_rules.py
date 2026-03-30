"""Regex-based PII detection for German/Austrian formats."""

import re
from dataclasses import dataclass


@dataclass
class Detection:
    start: int
    end: int
    entity_type: str
    value: str


# --- Patterns (ordered by priority: more specific first) ---

IBAN_DE = r"\bDE\d{2}\s?\d{4}\s?\d{4}\s?\d{4}\s?\d{4}\s?\d{2}\b"
IBAN_AT = r"\bAT\d{2}\s?\d{4}\s?\d{4}\s?\d{4}\s?\d{4}\b"
IBAN = re.compile(f"(?:{IBAN_DE}|{IBAN_AT})")

EMAIL = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")

PHONE = re.compile(
    r"(?:"
    # International: +49/+43/0049/0043
    r"(?:\+|00)(?:49|43)[\s/\-]?\(?\d{1,5}\)?[\s/\-]?\d{2,}(?:[\s/\-]?\d+)*"
    r"|"
    # National with parenthesized area code: (0123) 456789
    r"\(0\d{1,5}\)[\s/\-]?\d{2,}(?:[\s/\-]?\d+)*"
    r"|"
    # National: 0xxx followed by number block(s)
    r"0\d{1,5}[\s/\-]\d{2,}(?:[\s/\-]?\d+)*"
    r")"
)

IP = re.compile(
    r"\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}"
    r"(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b"
)

# Street name + house number (German suffixes)
STRASSE = re.compile(
    r"\b\w*(?:straße|strasse)\s+\d+[a-zA-Z]?\b"
    r"|\b[A-ZÄÖÜ]\w*(?:-\w+)*str\.\s+\d+[a-zA-Z]?\b"
    r"|\b\w*(?:weg|gasse|allee|ring|damm|ufer|chaussee)\s+\d+[a-zA-Z]?\b",
    re.UNICODE,
)

# PLZ + city name on same line (e.g. "47805 Krefeld", "80331 München Schwabing")
_PLZ_CITY = re.compile(
    r"(?<!\d)([1-9]\d{3,4})[ \t]+([A-ZÄÖÜ][a-zäöüß]+(?:[ \t][A-ZÄÖÜ][a-zäöüß]+){0,2})",
    re.UNICODE,
)

# PLZ after explicit keyword
_PLZ_KEYWORD = re.compile(r"(?:PLZ|Postleitzahl)[:\s]+(\d{4,5})")

# PLZ after street + house number + comma/newline
_PLZ_AFTER_STREET = re.compile(
    r"(?:(?:stra(?:ss|ß)e|str\.|weg|gasse|platz|allee)\s+\d+[a-zA-Z]?\s*[,\n]\s*)(\d{4,5})",
    re.IGNORECASE | re.UNICODE,
)

# Ordered by priority (higher = wins on overlap)
_PATTERNS = [
    (IBAN, "IBAN"),
    (EMAIL, "EMAIL"),
    (PHONE, "PHONE"),
    (IP, "IP"),
    (STRASSE, "STRASSE"),
]


def _find_address_parts(text: str) -> list[Detection]:
    """Find PLZ and ORT (city) detections from address patterns."""
    detections = []

    # PLZ + city: both get their own Detection
    for m in _PLZ_CITY.finditer(text):
        plz, city = m.group(1), m.group(2)
        plz_start = m.start(1)
        city_start = m.start(2)
        detections.append(Detection(start=plz_start, end=plz_start + len(plz), entity_type="PLZ", value=plz))
        detections.append(Detection(start=city_start, end=city_start + len(city), entity_type="ORT", value=city))

    # PLZ after keyword (no city)
    for m in _PLZ_KEYWORD.finditer(text):
        plz = m.group(1)
        start = m.start(1)
        detections.append(Detection(start=start, end=start + len(plz), entity_type="PLZ", value=plz))

    # PLZ after street context (no city)
    for m in _PLZ_AFTER_STREET.finditer(text):
        plz = m.group(1)
        start = m.start(1)
        detections.append(Detection(start=start, end=start + len(plz), entity_type="PLZ", value=plz))

    return detections


def _spans_overlap(s1: int, e1: int, s2: int, e2: int) -> bool:
    return s1 < e2 and s2 < e1


def _remove_overlaps(detections: list[Detection]) -> list[Detection]:
    """Keep earlier-added (higher-priority) detections on overlap."""
    result: list[Detection] = []
    for det in detections:
        if not any(_spans_overlap(det.start, det.end, d.start, d.end) for d in result):
            result.append(det)
    return result


def find_all(text: str) -> list[Detection]:
    """Find all PII matches in text. Returns non-overlapping detections."""
    detections: list[Detection] = []
    for pattern, entity_type in _PATTERNS:
        for m in pattern.finditer(text):
            detections.append(
                Detection(start=m.start(), end=m.end(), entity_type=entity_type, value=m.group())
            )
    # Address parts last (most ambiguous)
    detections.extend(_find_address_parts(text))
    return _remove_overlaps(detections)
