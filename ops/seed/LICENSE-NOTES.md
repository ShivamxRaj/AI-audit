# Dataset Licence & Attribution Notes (v1)

> **Rule (Roadmap §1.1 & §12):** Check each dataset's licence and URL before copying files onto company disk. Never store raw PCAPs or malware binaries on the demo VM.

## 1. Internal Synthetic Fixture (`fixture-20.json`)
- **Source:** Authored internally for `AI Agent Audit & Accuracy Dashboard` v1 local/CI verification.
- **Retrieval Date:** 2026-12-15
- **Licence:** Internal / MIT (project repository)
- **Modifications:** 20 synthetic alert cases (10 `attack`, 10 `benign`), including 1 XSS test payload in `input.body` to verify plain-text escaping.

## 2. Primary Mixed Public Dataset (Pending Download / Verification)
- **Recommended Source:** CIC-IDS2017 — `https://www.unb.ca/cic/datasets/ids-2017.html`
- **Retrieval Date:** *(fill when downloaded)*
- **Licence:** *(verify UNB CIC research/redistribution terms before copying to demo VM)*
- **Modifications:**
  - Offline stratified sample via `ops/seed/convert_dataset.py` (`>=50` attack, `>=50` benign).
  - Converted from CSV network flow rows into plain-text alert-shaped `AuditCase` JSON (`schema_version: 1`).
  - No raw PCAP files imported.
