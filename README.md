# pii-scrubber

Entfernt personenbezogene Daten (PII) aus deutschen/österreichischen Texten und ersetzt sie durch deterministische Platzhalter — damit du Texte sicher in LLMs wie Claude oder GPT eingeben kannst.

## Was wird erkannt?

| Typ | Beispiel | Platzhalter |
|---|---|---|
| E-Mail | `max.mueller@example.de` | `{{EMAIL_1}}` |
| Telefon (DE/AT) | `+49 151 12345678`, `0123/456789` | `{{PHONE_1}}` |
| IBAN | `DE89 3704 0044 0532 0130 00` | `{{IBAN_1}}` |
| IP-Adresse | `192.168.1.42` | `{{IP_1}}` |
| PLZ (mit Kontext) | `80331 München`, `PLZ: 1010` | `{{PLZ_1}}` |
| Personen | `Max Müller` | `{{PERSON_1}}` *(nur mit `--mlx`)* |
| Firmen | `Muster GmbH` | `{{COMPANY_1}}` *(nur mit `--mlx`)* |
| Orte | `München` | `{{LOCATION_1}}` *(nur mit `--mlx`)* |

**Deterministisch:** Dieselbe Entität bekommt immer denselben Platzhalter — auch über mehrere Dokumente hinweg (solange dieselbe Mapping-Datei verwendet wird).

---

## Installation

```bash
# Keine Abhängigkeiten für den Regex-Modus (nur Python 3.9+)
git clone ...
cd pii-scrubber

# Optional: MLX-NER für Namen, Firmen, Orte (nur Apple Silicon)
pip install mlx-lm
```

---

## Schnellstart

### Text anonymisieren

```bash
# Aus stdin
echo "Kontakt: max@example.de, Tel: +49 151 12345678" | python3 scrub.py

# Aus Datei
python3 scrub.py --input dokument.txt

# Mit MLX-NER (erkennt zusätzlich Namen, Firmen, Orte)
python3 scrub.py --input dokument.txt --mlx
```

Ausgabe (anonymisierter Text auf stdout, Statusmeldung auf stderr):
```
Kontakt: {{EMAIL_1}}, Tel: {{PHONE_1}}
[pii-scrubber] 2 PII-Entitäten ersetzt. Mapping gespeichert in pii_map.json
```

### LLM-Antwort zurücksetzen

Nach dem LLM-Aufruf enthält die Antwort noch die Platzhalter. Diese kannst du wieder durch die Originaldaten ersetzen:

```bash
echo "{{PERSON_1}} ist erreichbar unter {{EMAIL_1}}." | python3 scrub.py --restore
```

Ausgabe:
```
Max Müller ist erreichbar unter max.mueller@example.de.
```

---

## Typischer Workflow

```bash
# 1. Text anonymisieren
python3 scrub.py -i brief.txt -m session.json > brief_anon.txt

# 2. brief_anon.txt in Claude/GPT eingeben, Antwort in antwort_anon.txt speichern

# 3. Antwort zurücksetzen
python3 scrub.py --restore -m session.json -i antwort_anon.txt
```

---

## Optionen

```
python3 scrub.py [Optionen]

  --input, -i PATH      Eingabedatei (Standard: stdin)
  --mlx                 MLX-NER aktivieren (erkennt Namen, Firmen, Orte)
  --restore             Platzhalter zurück in Originaldaten ersetzen
  --map-file, -m PATH   Pfad zur Mapping-Datei (Standard: pii_map.json)
```

---

## Mehrere Dokumente — gleiche Session

Wenn du mehrere Dokumente mit derselben Mapping-Datei verarbeitest, werden neue Entitäten fortlaufend nummeriert und bekannte Entitäten wieder erkannt:

```bash
python3 scrub.py -i dok1.txt -m projekt.json > dok1_anon.txt
python3 scrub.py -i dok2.txt -m projekt.json > dok2_anon.txt
# Max Müller ist in beiden Dokumenten immer {{PERSON_1}}
```

---

## MLX-NER: Erste Nutzung

Beim ersten Aufruf mit `--mlx` wird das Modell `mlx-community/Qwen3-1.7B-4bit` (~1 GB) heruntergeladen und lokal gespeichert. Danach läuft alles offline.

```bash
python3 scrub.py --input text.txt --mlx
# Erster Start: Modell wird heruntergeladen...
# Folgestarts: Modell aus lokalem Cache
```

---

## Hinweise

- **PLZ:** Werden nur mit Adresskontext erkannt (z. B. `80331 München` oder `PLZ: 1010`), nicht als bloße Ziffernfolge — um Fehlerkennungen bei Jahreszahlen, Mengen etc. zu vermeiden.
- **Reihenfolge:** Regex-Treffer haben immer Vorrang vor MLX-Treffern bei Überlappungen.
- **Sicherheit:** Das Mapping wird lokal gespeichert. Gib die `pii_map.json` niemals weiter.
