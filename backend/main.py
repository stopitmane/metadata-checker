"""
main.py — FastAPI application for Document Metadata Mutation Checker
"""

import os
import json
import uuid
import tempfile
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from extractor import extract_metadata
from checker import run_checks
from scorer import compute_score, recommended_action

app = FastAPI(
    title="Document Metadata Mutation Checker",
    description="Uploads a document and returns a structured metadata risk report.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".docx"}
MAX_FILE_SIZE_MB = 50


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/analyze")
async def analyze_document(file: UploadFile = File(...)) -> JSONResponse:
    # Validate extension
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type '{suffix}'. Supported: {', '.join(ALLOWED_EXTENSIONS)}",
        )

    # Read file content
    content = await file.read()
    size_mb = len(content) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({size_mb:.1f} MB). Maximum allowed: {MAX_FILE_SIZE_MB} MB.",
        )

    # Write to temp file
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(content)
        tmp_path = tmp.name

    try:
        # Extract → Check → Score
        meta = extract_metadata(tmp_path)
        findings = run_checks(meta)
        score_result = compute_score(findings)
        action = recommended_action(score_result["risk_level"], findings)

        # Build clean metadata display (exclude internal keys)
        EXCLUDED_META_KEYS = {"raw_metadata", "raw_exif", "extraction_errors"}
        clean_meta = {k: v for k, v in meta.items() if k not in EXCLUDED_META_KEYS and v is not None}

        report: dict[str, Any] = {
            "document_name": file.filename,
            "file_type": meta.get("file_type", "unknown"),
            "file_size_bytes": meta.get("file_size_bytes"),
            "metadata_risk_score": score_result["score"],
            "metadata_risk_level": score_result["risk_level"],
            "summary": score_result["summary"],
            "extracted_metadata": clean_meta,
            "findings": findings,
            "score_breakdown": score_result["score_breakdown"],
            "recommended_action": action,
            "extraction_errors": meta.get("extraction_errors", []),
            "raw_metadata": meta.get("raw_metadata") or meta.get("raw_exif"),
        }

        return JSONResponse(content=report)

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {e}")
    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass


@app.post("/compare")
async def compare_documents(
    file_a: UploadFile = File(...),
    file_b: UploadFile = File(...),
) -> JSONResponse:
    """Bonus: compare metadata of two documents side-by-side."""
    results = {}
    tmp_paths = []

    for label, upload in [("file_a", file_a), ("file_b", file_b)]:
        suffix = Path(upload.filename or "").suffix.lower()
        if suffix not in ALLOWED_EXTENSIONS:
            raise HTTPException(status_code=415, detail=f"Unsupported file: {upload.filename}")
        content = await upload.read()
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(content)
            tmp_paths.append(tmp.name)
        try:
            meta = extract_metadata(tmp_paths[-1])
            findings = run_checks(meta)
            score_result = compute_score(findings)
            EXCLUDED = {"raw_metadata", "raw_exif", "extraction_errors"}
            results[label] = {
                "document_name": upload.filename,
                "metadata_risk_score": score_result["score"],
                "metadata_risk_level": score_result["risk_level"],
                "extracted_metadata": {k: v for k, v in meta.items() if k not in EXCLUDED and v is not None},
                "findings": findings,
            }
        except Exception as e:
            results[label] = {"error": str(e)}

    for p in tmp_paths:
        try:
            os.unlink(p)
        except Exception:
            pass

    # Diff the metadata fields
    meta_a = results.get("file_a", {}).get("extracted_metadata", {})
    meta_b = results.get("file_b", {}).get("extracted_metadata", {})
    all_keys = set(meta_a.keys()) | set(meta_b.keys())
    diff = {}
    for k in sorted(all_keys):
        va, vb = meta_a.get(k), meta_b.get(k)
        if va != vb:
            diff[k] = {"file_a": va, "file_b": vb}

    return JSONResponse(content={"file_a": results["file_a"], "file_b": results["file_b"], "differences": diff})
