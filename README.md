# PRISM
**Policy Regulatory Intelligence and System Mapping**

PRISM is a Python framework that automatically monitors federal policy sources, maps new regulatory requirements to NIST 800-53 Rev 5 security controls, evaluates which of your systems are affected, and generates plain-language impact briefs, control gap analyses, and draft POA&M items — with confidence scoring throughout.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         PRISM Pipeline                          │
├─────────────────────────────────────────────────────────────────┤
│  Layer 1: Policy Ingestion Engine                               │
│    • Federal Register RSS + REST API                            │
│    • CISA Advisories + News RSS                                 │
│    • Confidence-scored extraction (title, abstract, full text)  │
│    • Low-confidence items flagged for human review              │
├─────────────────────────────────────────────────────────────────┤
│  Layer 2: Control Delta Engine                                  │
│    • TF-IDF semantic similarity vs. NIST 800-53 Rev 5 catalog   │
│    • Keyword matching per control family                        │
│    • Explicit control ID extraction (AC-2, SI-3, etc.)         │
│    • Per-control confidence scoring                             │
├─────────────────────────────────────────────────────────────────┤
│  Layer 3: System Applicability Engine                           │
│    • Evaluates impact level (Low / Moderate / High) baselines   │
│    • Data classification triggers (PII, CUI, FOUO)             │
│    • Per-system control gap identification                      │
├─────────────────────────────────────────────────────────────────┤
│  Layer 4: Output Engine                                         │
│    • Plain-language impact briefs (Markdown)                    │
│    • Control gap analysis reports                               │
│    • Draft POA&M items with milestones and priority             │
│    • Machine-readable JSON summaries                            │
└─────────────────────────────────────────────────────────────────┘
```

---

## Quick Start

```bash
# Clone and install dependencies
git clone https://github.com/SiddRavi101/PRISM.git
cd PRISM
pip install -r requirements.txt

# Copy and configure environment
cp .env.example .env

# Run the full pipeline
python main.py

# Filter to specific sources
python main.py --sources federal_register

# Adjust confidence threshold and document limit
python main.py --threshold 0.70 --max-docs 20

# Run tests
pytest tests/ -v
```

---

## Project Structure

```
PRISM/
├── main.py                     # CLI entry point (Rich console output)
├── requirements.txt
├── setup.py
├── .env.example
├── config/
│   └── settings.py             # Environment config
├── data/
│   ├── nist_800_53_rev5.json   # NIST 800-53 Rev 5 control catalog
│   └── systems.json            # Your system inventory
├── prism/
│   ├── ingestion/              # Layer 1: Policy Ingestion
│   │   ├── models.py           # PolicyDocument, ExtractionMetadata
│   │   ├── federal_register.py # Federal Register RSS + API
│   │   └── cisa.py             # CISA advisories + news
│   ├── delta/                  # Layer 2: Control Delta Engine
│   │   ├── models.py           # ControlMapping, PolicyDelta
│   │   ├── nist_loader.py      # NIST catalog loader
│   │   └── engine.py           # TF-IDF + keyword + explicit ID matching
│   ├── applicability/          # Layer 3: System Applicability
│   │   ├── models.py           # SystemProfile, SystemApplicabilityResult
│   │   └── engine.py           # Impact-level and classification logic
│   ├── output/                 # Layer 4: Output Engine
│   │   ├── models.py           # ImpactBrief, ControlGapItem, POAMItem
│   │   ├── brief_generator.py  # Plain-language impact briefs
│   │   ├── gap_analyzer.py     # Control gap analysis
│   │   ├── poam_generator.py   # Draft POA&M items
│   │   └── engine.py           # Orchestrates all output types
│   └── pipeline.py             # Full pipeline orchestrator
├── tests/
│   ├── conftest.py             # Shared fixtures
│   ├── test_ingestion.py
│   ├── test_delta.py
│   ├── test_applicability.py
│   ├── test_output.py
│   └── test_pipeline.py
└── output/                     # Generated reports (git-ignored)
```

---

## Confidence Scoring

Every extracted value and control mapping carries a confidence score (0.0–1.0). Items below the configurable threshold (default: **0.65**) are:

- Marked `needs_review = True`
- Flagged in the impact brief's **Review Flags** section  
- Annotated in POA&M items with `⚠ LOW CONFIDENCE — Human validation required`

| Method | Typical Confidence |
|--------|-------------------|
| Explicit control ID in text (e.g. "AC-2") | 0.95 |
| TF-IDF semantic match + impact modifiers | 0.65–0.90 |
| Keyword matching | 0.50–0.85 |
| RSS feed summary (no full text) | 0.50–0.70 |
| Failed HTML scrape / missing field | 0.30–0.40 |

---

## Customizing Your System Inventory

Edit `data/systems.json` to reflect your actual systems:

```json
{
  "systems": [
    {
      "id": "SYS-001",
      "name": "My System",
      "description": "Description",
      "impact_level": "moderate",
      "data_classifications": ["PII", "FOUO"],
      "owner": "Owner Name",
      "environment": "cloud",
      "interconnections": ["SYS-002"]
    }
  ]
}
```

**Impact levels:** `low`, `moderate`, `high`  
**Data classifications:** `PUBLIC`, `FOUO`, `CUI`, `PII`, `CONTROLLED_UNCLASSIFIED`

---

## Output Files

Each pipeline run writes to `./output/` (configurable via `--output-dir`):

| File | Contents |
|------|---------|
| `brief_<policy>_<ts>.md` | Plain-language impact brief |
| `gap_<policy>_<ts>.md` | Control gap analysis |
| `poam_<policy>_<ts>.md` | Draft POA&M items |
| `summary_<policy>_<ts>.json` | Machine-readable summary |

---

## Extending PRISM

**Add a new ingestion source:** Subclass `BaseIngester` in `prism/ingestion/` and yield `PolicyDocument` objects. Register it in `prism/pipeline.py`.

**Use the full NIST 800-53 catalog:** Download the OSCAL JSON from [NIST CSRC](https://csrc.nist.gov/publications/detail/sp/800-53/rev-5/final) and adapt the loader in `prism/delta/nist_loader.py`.

**Integrate with a ticketing system:** Consume `PRISMReport.poam_items` and POST to Jira/ServiceNow from a post-pipeline hook.

---

## License

MIT
