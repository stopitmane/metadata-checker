"""
checker.py — Rule-based metadata mutation checks.

Each check returns a Finding dict:
  {
    "id": str,
    "title": str,
    "severity": "Low" | "Medium" | "High",
    "confidence": float (0.0–1.0),
    "explanation": str,
    "technical_detail": str,
    "category": str,
  }

Important: findings are *signals*, not proof of tampering.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Any, Optional

# ── Tools that are commonly used for post-creation editing/conversion ──────────
EDITING_TOOLS_PATTERNS = [
    (re.compile(r"adobe\s+acrobat", re.I), "Adobe Acrobat"),
    (re.compile(r"preview", re.I), "Preview (macOS)"),
    (re.compile(r"photoshop", re.I), "Adobe Photoshop"),
    (re.compile(r"illustrator", re.I), "Adobe Illustrator"),
    (re.compile(r"canva", re.I), "Canva"),
    (re.compile(r"smallpdf|ilovepdf|pdf24|sejda|pdf2go|pdfcandy", re.I), "Online PDF editor"),
    (re.compile(r"scanner|scan\s*soft|nuance|readiris|abbyy|finereader", re.I), "Scanner software"),
    (re.compile(r"libreoffice|openoffice", re.I), "LibreOffice / OpenOffice"),
    (re.compile(r"google\s+docs|google\s+drive", re.I), "Google Docs / Drive"),
    (re.compile(r"pdfelement|wondershare", re.I), "PDFelement"),
    (re.compile(r"foxit", re.I), "Foxit PDF"),
    (re.compile(r"nitro", re.I), "Nitro PDF"),
    (re.compile(r"pdf\s*escape|pdf\s*pro|pdf\s*expert|pdf\s*sam", re.I), "PDF editing tool"),
    (re.compile(r"inkscape", re.I), "Inkscape"),
    (re.compile(r"quartz", re.I), "Quartz (macOS printing system)"),
]

CREATOR_TOOLS_PATTERNS = [
    (re.compile(r"microsoft\s+word", re.I), "Microsoft Word"),
    (re.compile(r"microsoft\s+excel", re.I), "Microsoft Excel"),
    (re.compile(r"microsoft\s+powerpoint", re.I), "Microsoft PowerPoint"),
    (re.compile(r"latex|pdflatex|xelatex|lualatex", re.I), "LaTeX"),
    (re.compile(r"wkhtmltopdf|weasyprint|puppeteer|playwright|headless\s*chrome", re.I), "HTML-to-PDF tool"),
    (re.compile(r"reportlab|fpdf|pdfkit|jspdf", re.I), "Programmatic PDF library"),
]


def _parse_iso(date_str: Optional[str]) -> Optional[datetime]:
    if not date_str:
        return None
    s = date_str.strip()
    for fmt, length in [
        ("%Y-%m-%dT%H:%M:%S.%f", 26),
        ("%Y-%m-%dT%H:%M:%S",    19),
        ("%Y-%m-%d %H:%M:%S",    19),
        ("%Y-%m-%d",             10),
        ("%Y",                    4),
    ]:
        try:
            return datetime.strptime(s[:length], fmt)
        except ValueError:
            continue
    return None


def _tool_name(value: Optional[str]) -> Optional[str]:
    """Return matched tool label or None."""
    if not value:
        return None
    for pattern, label in EDITING_TOOLS_PATTERNS + CREATOR_TOOLS_PATTERNS:
        if pattern.search(value):
            return label
    return None


def _is_editing_tool(value: Optional[str]) -> tuple[bool, str]:
    if not value:
        return False, ""
    for pattern, label in EDITING_TOOLS_PATTERNS:
        if pattern.search(value):
            return True, label
    return False, ""


def _is_creator_tool(value: Optional[str]) -> tuple[bool, str]:
    if not value:
        return False, ""
    for pattern, label in CREATOR_TOOLS_PATTERNS:
        if pattern.search(value):
            return True, label
    return False, ""


def _finding(
    fid: str,
    title: str,
    severity: str,
    confidence: float,
    explanation: str,
    technical_detail: str,
    category: str,
) -> dict:
    return {
        "id": fid,
        "title": title,
        "severity": severity,
        "confidence": round(confidence, 2),
        "explanation": explanation,
        "technical_detail": technical_detail,
        "category": category,
    }


# ─────────────────────────────────────────────────────────────────────────────
#  PDF CHECKS
# ─────────────────────────────────────────────────────────────────────────────

def check_pdf(meta: dict[str, Any]) -> list[dict]:
    findings: list[dict] = []

    created_raw = meta.get("created_date")
    modified_raw = meta.get("modified_date")
    creator = meta.get("creator") or ""
    producer = meta.get("producer") or ""
    author = meta.get("author")
    title = meta.get("title")
    raw_meta = meta.get("raw_metadata", {})
    xmp = meta.get("xmp_metadata") or {}
    has_incremental = meta.get("has_incremental_updates", False)

    created_dt = _parse_iso(created_raw)
    modified_dt = _parse_iso(modified_raw)

    # ── DATE CHECKS ──────────────────────────────────────────────────────────

    if not created_raw and not modified_raw:
        findings.append(_finding(
            "DATE_MISSING_BOTH",
            "Creation and modification dates are absent",
            "Medium", 0.65,
            "Neither the creation date nor the modification date was found in this document's metadata. "
            "While some tools strip dates intentionally (e.g. privacy-focused exporters), the complete "
            "absence of date metadata is unusual for most standard document workflows.",
            f"CreationDate: {created_raw!r}, ModDate: {modified_raw!r}",
            "dates",
        ))
    elif not created_raw and modified_raw:
        findings.append(_finding(
            "DATE_MISSING_CREATED",
            "Modification date present but creation date is absent",
            "Medium", 0.70,
            "A modification date was recorded but the creation date is missing. This pattern can occur "
            "when a document is saved in a tool that writes ModDate but omits CreationDate, or when the "
            "original creation timestamp was removed during processing.",
            f"CreationDate: None, ModDate: {modified_raw!r}",
            "dates",
        ))

    # Invalid/unusual date format
    for label, raw_val in [("creation", created_raw), ("modification", modified_raw)]:
        if raw_val and not _parse_iso(raw_val) and raw_val not in (None, ""):
            findings.append(_finding(
                f"DATE_FORMAT_INVALID_{label.upper()}",
                f"Unusual or invalid {label} date format",
                "Low", 0.55,
                f"The {label} date value could not be parsed as a standard date. Unusual date strings "
                "can occur from non-compliant PDF writers or from manual metadata editing.",
                f"Raw value: {raw_val!r}",
                "dates",
            ))

    if created_dt and modified_dt:
        delta = modified_dt - created_dt

        if delta.total_seconds() < 0:
            findings.append(_finding(
                "DATE_MODIFIED_BEFORE_CREATED",
                "Modification date precedes creation date",
                "High", 0.85,
                "The recorded modification date is earlier than the creation date, which is logically "
                "inconsistent. This pattern may indicate that one or both timestamps were altered, or "
                "that the document was created and modified on systems with misconfigured clocks.",
                f"Created: {created_raw}, Modified: {modified_raw}, Delta: {delta}",
                "dates",
            ))
        elif delta > timedelta(days=365):
            years = delta.days // 365
            findings.append(_finding(
                "DATE_LARGE_GAP",
                f"Modification date is approximately {years} year(s) after creation date",
                "Low", 0.45,
                f"The document was last modified roughly {years} year(s) after it was created. "
                "This is common for long-lived documents (contracts, policies, templates) but may "
                "warrant a closer look in time-sensitive contexts.",
                f"Created: {created_raw}, Modified: {modified_raw}, Gap: {delta.days} days",
                "dates",
            ))
        elif timedelta(seconds=1) < delta < timedelta(seconds=10):
            findings.append(_finding(
                "DATE_SUSPICIOUSLY_CLOSE",
                "Creation and modification dates are nearly identical",
                "Low", 0.40,
                "The creation and modification timestamps are only a few seconds apart. This can happen "
                "during automated conversion or when a document is saved and immediately re-saved, but "
                "it can also appear when both fields are set programmatically at the same time.",
                f"Created: {created_raw}, Modified: {modified_raw}, Gap: {delta.total_seconds():.1f}s",
                "dates",
            ))

    # ── TOOL / SOFTWARE CHECKS ───────────────────────────────────────────────

    creator_is_editor, creator_tool = _is_editing_tool(creator)
    producer_is_editor, producer_tool = _is_editing_tool(producer)
    creator_is_creator_tool, creator_label = _is_creator_tool(creator)
    producer_is_creator_tool, producer_label = _is_creator_tool(producer)

    # Creator field contains editing tool
    if creator_is_editor:
        findings.append(_finding(
            "TOOL_CREATOR_IS_EDITOR",
            f"Creator field identifies an editing/conversion tool ({creator_tool})",
            "Low", 0.55,
            f"The document's Creator field references '{creator_tool}', which is commonly associated "
            "with editing, converting, or exporting PDFs rather than original authoring. This is a "
            "normal outcome for documents produced through certain workflows.",
            f"Creator: {creator!r}",
            "tools",
        ))

    # Producer field contains editing tool
    if producer_is_editor:
        findings.append(_finding(
            "TOOL_PRODUCER_IS_EDITOR",
            f"Producer field identifies an editing/conversion tool ({producer_tool})",
            "Low", 0.50,
            f"The Producer field references '{producer_tool}'. The Producer typically records the PDF "
            "rendering engine used at final output. The presence of an editing tool here suggests the "
            "document was processed or re-exported after its original creation.",
            f"Producer: {producer!r}",
            "tools",
        ))

    # Creator/Producer mismatch (one is a creation tool, other is editing tool)
    if creator and producer:
        c_edit, c_label = _is_editing_tool(creator)
        p_edit, p_label = _is_editing_tool(producer)
        c_orig, _ = _is_creator_tool(creator)
        p_orig, _ = _is_creator_tool(producer)

        if c_orig and p_edit:
            findings.append(_finding(
                "TOOL_CREATOR_PRODUCER_MISMATCH",
                "Document appears to have been created in one tool and processed in another",
                "Medium", 0.65,
                "The Creator field suggests the document originated in a standard authoring tool, "
                "while the Producer field indicates it was later processed by an editing or conversion "
                "application. This is a common workflow (e.g. Word → Acrobat) but is also consistent "
                "with post-creation editing.",
                f"Creator: {creator!r} → Producer: {producer!r}",
                "tools",
            ))
        elif creator.strip().lower() == producer.strip().lower():
            pass  # Same tool for both — normal, no flag
        elif creator and producer and creator.strip() != producer.strip():
            # Generic mismatch (not clearly creator/editor distinction)
            findings.append(_finding(
                "TOOL_CREATOR_PRODUCER_DIFFER",
                "Creator and Producer fields reference different software",
                "Low", 0.45,
                "The Creator and Producer metadata fields name different applications. While this can "
                "happen in normal multi-step document workflows, it indicates the document passed "
                "through more than one tool.",
                f"Creator: {creator!r}, Producer: {producer!r}",
                "tools",
            ))

    # ── XMP vs DocInfo mismatch ───────────────────────────────────────────────
    if xmp:
        xmp_creator = xmp.get("xmp_creator_tool")
        xmp_producer = xmp.get("pdf_producer")
        xmp_created = xmp.get("xmp_create_date")
        xmp_modified = xmp.get("xmp_modify_date")

        if xmp_creator and creator and xmp_creator.strip() != creator.strip():
            findings.append(_finding(
                "XMP_DOCINFO_CREATOR_MISMATCH",
                "XMP metadata and document info record different creator tools",
                "High", 0.80,
                "The document contains two sets of metadata: the classic PDF document info dictionary "
                "and the newer XMP stream. These record different Creator values, which is a strong "
                "indicator that one set was edited independently of the other — a pattern associated "
                "with manual metadata manipulation.",
                f"DocInfo Creator: {creator!r} vs XMP CreatorTool: {xmp_creator!r}",
                "structural",
            ))

        if xmp_created and created_raw and xmp_created[:10] != created_raw[:10]:
            findings.append(_finding(
                "XMP_DOCINFO_DATE_MISMATCH",
                "XMP and document info creation dates do not match",
                "High", 0.82,
                "The creation date in the XMP metadata stream differs from the creation date in the "
                "PDF document info dictionary. Consistent dates across both metadata sources are "
                "expected; a mismatch suggests one source was altered without updating the other.",
                f"DocInfo CreationDate: {created_raw!r} vs XMP CreateDate: {xmp_created!r}",
                "structural",
            ))

    # ── STRUCTURAL CHECKS ────────────────────────────────────────────────────

    if has_incremental:
        findings.append(_finding(
            "STRUCT_INCREMENTAL_UPDATES",
            "PDF contains incremental update sections",
            "Medium", 0.70,
            "The file contains multiple content sections appended after the original — a structure "
            "known as incremental updates. This is the standard mechanism used by PDF editors to "
            "add annotations, fill forms, or apply digital signatures without rewriting the whole "
            "file. It is also the mechanism used when content is added or changed post-creation.",
            "Multiple %%EOF markers detected in file body",
            "structural",
        ))

    if meta.get("is_encrypted"):
        findings.append(_finding(
            "STRUCT_ENCRYPTED",
            "Document is encrypted or password-protected",
            "Low", 0.50,
            "The document is encrypted. Full metadata extraction was not possible. "
            "Encryption is used legitimately for privacy but also limits forensic inspection.",
            "is_encrypted: True",
            "structural",
        ))

    # ── MISSING FIELDS ───────────────────────────────────────────────────────

    if not author:
        findings.append(_finding(
            "META_MISSING_AUTHOR",
            "Author field is empty or absent",
            "Low", 0.35,
            "The author metadata field is not set. This is common — many tools, especially "
            "automated or programmatic ones, do not populate author metadata by default. "
            "Alone, this is a weak signal.",
            f"Author: {author!r}",
            "missing_fields",
        ))

    if not title:
        findings.append(_finding(
            "META_MISSING_TITLE",
            "Title field is empty or absent",
            "Low", 0.25,
            "The document title metadata is not set. Untitled documents are extremely common "
            "and should not be treated as a suspicious indicator on their own.",
            f"Title: {title!r}",
            "missing_fields",
        ))

    if not creator and not producer:
        findings.append(_finding(
            "META_MISSING_CREATOR_PRODUCER",
            "Both Creator and Producer fields are absent",
            "Medium", 0.60,
            "Neither the Creator nor the Producer field contains a value. "
            "Most PDF-generating tools populate at least one of these fields. "
            "Their absence could indicate metadata was stripped, or that an unusual tool was used.",
            f"Creator: {creator!r}, Producer: {producer!r}",
            "missing_fields",
        ))

    return findings


# ─────────────────────────────────────────────────────────────────────────────
#  IMAGE CHECKS (BONUS)
# ─────────────────────────────────────────────────────────────────────────────

def check_image(meta: dict[str, Any]) -> list[dict]:
    findings: list[dict] = []
    software = meta.get("software") or ""
    created_raw = meta.get("created_date")
    modified_raw = meta.get("modified_date")
    raw_exif = meta.get("raw_exif", {})

    if not raw_exif:
        findings.append(_finding(
            "IMG_NO_EXIF",
            "No EXIF metadata found",
            "Medium", 0.60,
            "The image contains no EXIF metadata. EXIF data is normally embedded by camera "
            "firmware or photo editing software. Its absence may indicate the metadata was stripped, "
            "or that the image was generated or exported without embedding EXIF.",
            "raw_exif is empty",
            "missing_fields",
        ))
        return findings

    edit_match, edit_label = _is_editing_tool(software)
    if edit_match:
        findings.append(_finding(
            "IMG_EDITED_SOFTWARE",
            f"Image was processed by editing software ({edit_label})",
            "Low", 0.55,
            f"The Software EXIF field records '{edit_label}', which is a photo editing or processing "
            "application. This indicates the image was processed after capture and does not confirm tampering.",
            f"Software: {software!r}",
            "tools",
        ))

    if not meta.get("camera_make") and not meta.get("camera_model"):
        findings.append(_finding(
            "IMG_NO_CAMERA_INFO",
            "No camera make or model recorded",
            "Low", 0.40,
            "Camera identification fields are absent. This is normal for screenshots, scanned images, "
            "or images generated/exported by software rather than captured by a camera.",
            "Make and Model EXIF fields are empty",
            "missing_fields",
        ))

    return findings


# ─────────────────────────────────────────────────────────────────────────────
#  DOCX CHECKS (BONUS)
# ─────────────────────────────────────────────────────────────────────────────

def check_docx(meta: dict[str, Any]) -> list[dict]:
    findings: list[dict] = []
    author = meta.get("author") or ""
    last_mod_by = meta.get("last_modified_by") or ""
    created_raw = meta.get("created_date")
    modified_raw = meta.get("modified_date")
    revision = meta.get("revision")

    created_dt = _parse_iso(created_raw)
    modified_dt = _parse_iso(modified_raw)

    if author and last_mod_by and author.strip() != last_mod_by.strip():
        findings.append(_finding(
            "DOCX_DIFFERENT_MODIFIER",
            "Document was last modified by a different user than the original author",
            "Medium", 0.65,
            f"The original Author field and the Last Modified By field record different names: "
            f"'{author}' vs '{last_mod_by}'. This means someone other than the original author "
            "made the most recent changes to the document.",
            f"Author: {author!r}, LastModifiedBy: {last_mod_by!r}",
            "tools",
        ))

    if revision and int(revision) > 20:
        findings.append(_finding(
            "DOCX_HIGH_REVISION",
            f"Document has a high revision count ({revision})",
            "Low", 0.40,
            f"The document records {revision} revisions. A high revision count may reflect "
            "normal iterative editing, but can also indicate the document was heavily modified "
            "over time or that revision tracking was used to conceal changes.",
            f"Revision: {revision}",
            "structural",
        ))

    if created_dt and modified_dt and (modified_dt - created_dt).total_seconds() < 0:
        findings.append(_finding(
            "DOCX_DATE_MODIFIED_BEFORE_CREATED",
            "Modification date precedes creation date",
            "High", 0.85,
            "The recorded modification date is earlier than the creation date. This is logically "
            "inconsistent and may indicate metadata was altered.",
            f"Created: {created_raw}, Modified: {modified_raw}",
            "dates",
        ))

    return findings


# ─────────────────────────────────────────────────────────────────────────────
#  PUBLIC ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────

def run_checks(meta: dict[str, Any]) -> list[dict]:
    file_type = meta.get("file_type", "")
    if "pdf" in file_type:
        return check_pdf(meta)
    elif "image" in file_type or file_type in ("image/jpeg", "image/png"):
        return check_image(meta)
    elif "wordprocessingml" in file_type or file_type.endswith(".docx"):
        return check_docx(meta)
    return []
