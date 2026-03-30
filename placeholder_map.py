"""Deterministic placeholder mapping with bidirectional lookup and JSON persistence."""

import json
import os
import re


class PlaceholderMap:
    def __init__(self):
        # entity_type -> {normalized_value: placeholder_string}
        self._forward: dict[str, dict[str, str]] = {}
        # placeholder_string -> original_value (first-seen form)
        self._reverse: dict[str, str] = {}
        # entity_type -> next counter
        self._counters: dict[str, int] = {}

    def get_or_create(self, entity_type: str, original_value: str) -> str:
        normalized = self._normalize(entity_type, original_value)
        if entity_type not in self._forward:
            self._forward[entity_type] = {}
            self._counters[entity_type] = 1
        if normalized in self._forward[entity_type]:
            return self._forward[entity_type][normalized]
        n = self._counters[entity_type]
        self._counters[entity_type] = n + 1
        placeholder = f"{{{{{entity_type}_{n}}}}}"
        self._forward[entity_type][normalized] = placeholder
        self._reverse[placeholder] = original_value
        return placeholder

    @staticmethod
    def _normalize(entity_type: str, value: str) -> str:
        if entity_type == "IBAN":
            return value.replace(" ", "").upper()
        if entity_type == "EMAIL":
            return value.lower()
        if entity_type == "PHONE":
            return re.sub(r"[^\d+]", "", value)
        return value

    def replace_all(self, text: str, detections: list) -> str:
        sorted_dets = sorted(detections, key=lambda d: d.start, reverse=True)
        for det in sorted_dets:
            placeholder = self.get_or_create(det.entity_type, det.value)
            text = text[:det.start] + placeholder + text[det.end:]
        return text

    def restore(self, text: str) -> str:
        for placeholder, original in self._reverse.items():
            text = text.replace(placeholder, original)
        return text

    def save(self, path: str) -> None:
        directory = os.path.dirname(path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        data = {
            "forward": self._forward,
            "reverse": self._reverse,
            "counters": self._counters,
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    @classmethod
    def load(cls, path: str) -> "PlaceholderMap":
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        pm = cls()
        pm._forward = data["forward"]
        pm._reverse = data["reverse"]
        pm._counters = {k: int(v) for k, v in data["counters"].items()}
        return pm

    @classmethod
    def load_or_create(cls, path: str) -> "PlaceholderMap":
        if os.path.exists(path):
            return cls.load(path)
        pm = cls()
        pm.save(path)
        return pm
