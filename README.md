# MetaCheck — Document Metadata Mutation Checker

A full-stack tool that uploads a document, extracts its embedded metadata, and runs rule-based checks to surface suspicious patterns that may indicate post-creation editing or metadata alteration.

---

## Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.11+, FastAPI, uvicorn |
| PDF extraction | pypdf |
| Image extraction | Pillow (EXIF) |
| DOCX extraction | python-docx |
| Frontend | React 18, Vite |
| Styling | Custom CSS with CSS variables |

---

## Supported File Types

| Type | Support level |
|------|--------------|
| PDF  | Full (primary focus) |
| JPG / PNG | Bonus — EXIF extraction |
| DOCX | Bonus — core properties |

---

## Setup

### Prerequisites
- Python 3.11+
- Node.js 18+

### Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

API is now available at `http://localhost:8000`.  
Swagger docs: `http://localhost:8000/docs`

### Frontend

```bash
cd frontend
npm install
npm run dev
```

App is available at `http://localhost:3000`.

> The Vite dev server proxies `/analyze`, `/compare`, and `/health` to the backend automatically.

### Production build

```bash
cd frontend && npm run build
# Serve dist/ from any static host, or from FastAPI using StaticFiles
```

---

## API Endpoints

### `POST /analyze`
Upload a single document for metadata analysis.

**Request:** `multipart/form-data` with field `file`

**Response:**
```json
{
  "document_name": "invoice.pdf",
  "file_type": "application/pdf",
  "metadata_risk_score": 64,
  "metadata_risk_level": "Medium",
  "summary": "...",
  "extracted_metadata": { ... },
  "findings": [ { "id": "...", "title": "...", "severity": "Medium", "confidence": 0.7, "explanation": "...", "technical_detail": "...", "category": "dates" } ],
  "score_breakdown": [ ... ],
  "recommended_action": "...",
  "raw_metadata": { ... },
  "extraction_errors": []
}
```

### `POST /compare` (bonus)
Upload two documents and receive a side-by-side metadata diff.

**Request:** `multipart/form-data` with fields `file_a` and `file_b`

---

## Metadata Fields Extracted (PDF)

| Field | Source |
|-------|--------|
| `created_date` | /Info CreationDate |
| `modified_date` | /Info ModDate |
| `author` | /Info Author |
| `creator` | /Info Creator |
| `producer` | /Info Producer |
| `title` | /Info Title |
| `subject` | /Info Subject |
| `keywords` | /Info Keywords |
| `page_count` | Page tree |
| `pdf_version` | PDF header |
| `is_encrypted` | Encryption dict |
| `has_incremental_updates` | Multiple %%EOF markers |
| `xmp_metadata` | XMP stream (CreateDate, ModifyDate, CreatorTool, Producer) |
| `raw_metadata` | Full /Info dict |

---

## Rules Implemented

### Date checks
| Rule ID | Description | Severity |
|---------|-------------|----------|
| `DATE_MISSING_BOTH` | Neither creation nor modification date present | Medium |
| `DATE_MISSING_CREATED` | Modification date present but creation date absent | Medium |
| `DATE_FORMAT_INVALID` | Date string cannot be parsed as a standard date | Low |
| `DATE_MODIFIED_BEFORE_CREATED` | Modification timestamp precedes creation timestamp | **High** |
| `DATE_LARGE_GAP` | Modification date > 1 year after creation | Low |
| `DATE_SUSPICIOUSLY_CLOSE` | Creation and modification are within a few seconds | Low |

### Tool / software checks
| Rule ID | Description | Severity |
|---------|-------------|----------|
| `TOOL_CREATOR_IS_EDITOR` | Creator field names an editing/conversion tool | Low |
| `TOOL_PRODUCER_IS_EDITOR` | Producer field names an editing/conversion tool | Low |
| `TOOL_CREATOR_PRODUCER_MISMATCH` | Authoring tool in Creator, editing tool in Producer | Medium |
| `TOOL_CREATOR_PRODUCER_DIFFER` | Creator and Producer name different software | Low |

### Structural checks
| Rule ID | Description | Severity |
|---------|-------------|----------|
| `XMP_DOCINFO_CREATOR_MISMATCH` | XMP and DocInfo record different Creator tools | **High** |
| `XMP_DOCINFO_DATE_MISMATCH` | XMP and DocInfo record different creation dates | **High** |
| `STRUCT_INCREMENTAL_UPDATES` | PDF contains appended content sections (multiple %%EOF) | Medium |
| `STRUCT_ENCRYPTED` | Document is encrypted; full inspection not possible | Low |

### Missing field checks
| Rule ID | Description | Severity |
|---------|-------------|----------|
| `META_MISSING_AUTHOR` | Author field is empty | Low |
| `META_MISSING_TITLE` | Title field is empty | Low |
| `META_MISSING_CREATOR_PRODUCER` | Both Creator and Producer absent | Medium |

---

## Scoring Logic

```
base_score = Σ (severity_weight × confidence)   for each finding

severity_weight:  High=40,  Medium=20,  Low=8

cluster_bonus: +12 per category with 2+ findings
               (excluding "missing_fields" category — weak signals should not compound)

hard_cap: if ALL findings are Low severity → max score = 45 (cannot reach High)

final_score = min(base_score + cluster_bonus, 100)
```

### Risk thresholds

| Score | Level |
|-------|-------|
| 0–30 | Low |
| 31–65 | Medium |
| 66–100 | High |

### Design principles
- A single weak signal (missing author, one editing tool) cannot produce High risk.
- High severity findings (date inversion, XMP/DocInfo mismatch) carry substantial weight.
- Multiple related findings in the same category add a cluster bonus.
- Language throughout is deliberately hedged — findings are *indicators*, not proof.

---

## Limitations

- **No cryptographic verification.** This tool reads metadata only; it cannot verify digital signatures or detect steganographic content manipulation.
- **PDF date parsing.** Some non-standard PDF generators use unusual date string formats that may parse as raw strings rather than dates.
- **XMP extraction.** pypdf's XMP parsing is best-effort; deeply nested or namespaced XMP fields may not be fully surfaced.
- **Incremental update detection** is heuristic (%%EOF count). A legitimate signed PDF with an appended signature will trigger this finding.
- **EXIF extraction** requires JPEG/PNG files with embedded EXIF. Stripped or processed images yield limited metadata.
- **DOCX** support covers core properties only; embedded object metadata is not examined.
- **Encrypted PDFs** cannot be fully inspected without a password.

---

## What I Would Improve With More Time

1. **Deeper PDF structure analysis** — parse the cross-reference table to detect object-level incremental updates and identify which objects were modified.
2. **Digital signature verification** — detect and validate PDF digital signatures; flag unsigned vs signed.
3. **Font & resource metadata** — examine embedded fonts and ICC profiles for inconsistencies with stated creation tool.
4. **DOCX deep inspection** — examine tracked changes, revision history, and embedded objects for authorship anomalies.
5. **Side-by-side diff UI** — visual diff of two documents' metadata with highlighted changes in the frontend.
6. **Confidence calibration** — empirically tune confidence values using a labeled dataset of known-clean and known-tampered documents.
7. **PDF linearization check** — detect whether the file structure is consistent with a linearized ("fast web view") PDF, as non-linearized re-saves can indicate processing.
8. **Timezone consistency** — check whether date timezone offsets are self-consistent across fields.

---

## Project Structure

```
metadata-checker/
├── backend/
│   ├── main.py          # FastAPI app, /analyze and /compare endpoints
│   ├── extractor.py     # Metadata extraction (PDF, image, DOCX)
│   ├── checker.py       # Rule-based anomaly detection
│   ├── scorer.py        # Weighted risk scoring and report summaries
│   └── requirements.txt
└── frontend/
    ├── index.html
    ├── vite.config.js
    ├── package.json
    └── src/
        ├── main.jsx
        ├── App.jsx / App.css
        ├── index.css
        └── components/
            ├── Header.jsx / Header.css
            ├── UploadZone.jsx / UploadZone.css
            └── Report.jsx / Report.css
```

---

## Notes

Metadata signals are not absolute proof of tampering. This tool is designed to surface indicators that warrant further investigation — not to render verdicts. The report language reflects this deliberately. A metadata checker that screams "FRAUD" because someone opened a file in Preview is not a forensic tool.
