#!/usr/bin/env python3
"""PII Scrubber – Remove personally identifiable information from text."""

import argparse
import os
import sys

import regex_rules
from placeholder_map import PlaceholderMap


def parse_args():
    p = argparse.ArgumentParser(
        description="PII Scrubber – Entfernt personenbezogene Daten aus Texten",
    )
    p.add_argument("--input", "-i", help="Eingabedatei (Standard: stdin)")
    p.add_argument("--mlx", action="store_true", help="MLX-NER für Namen, Firmen, Orte aktivieren")
    p.add_argument("--restore", action="store_true", help="Platzhalter zurück in Originaldaten ersetzen")
    p.add_argument("--map-file", "-m", default="pii_map.json", help="Pfad zur Mapping-Datei (Standard: pii_map.json)")
    return p.parse_args()


def _spans_overlap(s1: int, e1: int, s2: int, e2: int) -> bool:
    return s1 < e2 and s2 < e1


def merge_detections(regex_dets, mlx_dets):
    """Merge detections from both stages. Regex wins on overlap."""
    merged = list(regex_dets)
    regex_spans = [(d.start, d.end) for d in regex_dets]
    for det in mlx_dets:
        if not any(_spans_overlap(det.start, det.end, rs, re_) for rs, re_ in regex_spans):
            merged.append(det)
    return merged


def main():
    args = parse_args()

    # Read input
    if args.input:
        with open(args.input, "r", encoding="utf-8") as f:
            text = f.read()
    else:
        text = sys.stdin.read()

    # --- Restore mode ---
    if args.restore:
        if not os.path.exists(args.map_file):
            print(f"Fehler: Mapping-Datei '{args.map_file}' nicht gefunden.", file=sys.stderr)
            sys.exit(1)
        pmap = PlaceholderMap.load(args.map_file)
        print(pmap.restore(text), end="")
        return

    # --- Scrub mode ---
    # Stage 1: Regex
    detections = regex_rules.find_all(text)

    # Stage 2: MLX NER (optional)
    if args.mlx:
        try:
            from mlx_ner import extract_entities_chunked
            mlx_dets = extract_entities_chunked(text)
            detections = merge_detections(detections, mlx_dets)
        except ImportError:
            print("Warnung: mlx-lm nicht installiert. Nur Regex-Modus aktiv.", file=sys.stderr)
            print("  Installieren mit: pip install mlx-lm", file=sys.stderr)
        except RuntimeError as e:
            print(f"Warnung: MLX-NER fehlgeschlagen: {e}", file=sys.stderr)
            print("Weiter mit Regex-Modus.", file=sys.stderr)

    # Load existing map or create a new one on first run
    pmap = PlaceholderMap.load_or_create(args.map_file)

    # Replace
    anonymized = pmap.replace_all(text, detections)
    pmap.save(args.map_file)

    print(anonymized, end="")
    print(
        f"\n[pii-scrubber] {len(detections)} PII-Entitäten ersetzt. "
        f"Mapping gespeichert in {args.map_file}",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
