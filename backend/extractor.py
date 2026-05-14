"""
extractor.py — Metadata extraction for PDF (and bonus: JPG/PNG/DOCX)
"""

import os
import re
from datetime import datetime
from typing import Any, Optional
from pathlib import Path


def parse_pdf_date(raw: str) -> Optional[str]:
    """
    Convert PDF date string (D:YYYYMMDDHHmmSSOHH'mm') to ISO-8601.
    Returns None if unparseable.
    """
    if not raw:
        return None
    raw = raw.strip()
    if raw.startswith("D:"):
        raw = raw[2:]
    # Try common PDF date pattern
    match = re.match(r"(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})", raw)
    if match:
        y, mo, d, h, mi, s = match.groups()
        try:
            return datetime(int(y), int(mo), int(d), int(h), int(mi), int(s)).isoformat()
        except ValueError:
            pass
    # Try just YYYY
    match = re.match(r"(\d{4})", raw)
    if match:
        return match.group(1)
    return raw  # return raw so we can flag it as unusual


def extract_pdf_metadata(file_path: str) -> dict[str, Any]:
    """Extract metadata from a PDF file using pypdf."""
    try:
        from pypdf import PdfReader
    except ImportError:
        from PyPDF2 import PdfReader

    path = Path(file_path)
    file_size = path.stat().st_size
    result: dict[str, Any] = {
        "file_name": path.name,
        "file_size_bytes": file_size,
        "file_type": "application/pdf",
        "pdf_version": None,
        "page_count": None,
        "is_encrypted": None,
        "created_date": None,
        "modified_date": None,
        "author": None,
        "creator": None,
        "producer": None,
        "title": None,
        "subject": None,
        "keywords": None,
        "raw_metadata": {},
        "xmp_metadata": None,
        "has_incremental_updates": False,
        "extraction_errors": [],
    }

    try:
        reader = PdfReader(file_path)
        result["is_encrypted"] = reader.is_encrypted

        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception:
                result["extraction_errors"].append("File is encrypted; partial extraction only.")
                return result

        # Page count
        try:
            result["page_count"] = len(reader.pages)
        except Exception as e:
            result["extraction_errors"].append(f"Page count failed: {e}")

        # PDF version
        try:
            result["pdf_version"] = reader.pdf_header  # e.g. '%PDF-1.7'
        except Exception:
            pass

        # Document info (classic /Info dict)
        info = reader.metadata
        if info:
            raw: dict[str, Any] = {}
            for k, v in info.items():
                raw[str(k)] = str(v) if v is not None else None
            result["raw_metadata"] = raw

            result["created_date"] = parse_pdf_date(info.get("/CreationDate") or info.get("CreationDate") or "")
            result["modified_date"] = parse_pdf_date(info.get("/ModDate") or info.get("ModDate") or "")
            result["author"] = info.get("/Author") or info.get("Author")
            result["creator"] = info.get("/Creator") or info.get("Creator")
            result["producer"] = info.get("/Producer") or info.get("Producer")
            result["title"] = info.get("/Title") or info.get("Title")
            result["subject"] = info.get("/Subject") or info.get("Subject")
            result["keywords"] = info.get("/Keywords") or info.get("Keywords")

        # XMP metadata
        try:
            xmp = reader.xmp_metadata
            if xmp:
                xmp_data = {}
                # Try to grab common XMP fields
                for attr in [
                    "dc_description", "dc_format", "dc_title", "dc_creator",
                    "xmp_create_date", "xmp_modify_date", "xmp_creator_tool",
                    "pdf_keywords", "pdf_producer",
                ]:
                    try:
                        val = getattr(xmp, attr, None)
                        if val is not None:
                            xmp_data[attr] = str(val)
                    except Exception:
                        pass
                result["xmp_metadata"] = xmp_data if xmp_data else None
        except Exception:
            pass

        # Detect incremental updates (linearized / append) by scanning raw bytes
        try:
            with open(file_path, "rb") as f:
                content = f.read()
            # Multiple %%EOF markers indicate appended/incremental updates
            eof_count = content.count(b"%%EOF")
            if eof_count > 1:
                result["has_incremental_updates"] = True
        except Exception:
            pass

    except Exception as e:
        result["extraction_errors"].append(f"General extraction error: {e}")

    return result


def extract_image_metadata(file_path: str) -> dict[str, Any]:
    """Extract EXIF metadata from JPG or PNG files."""
    from PIL import Image
    from PIL.ExifTags import TAGS

    path = Path(file_path)
    suffix = path.suffix.lower()
    mime = "image/jpeg" if suffix in (".jpg", ".jpeg") else "image/png"

    result: dict[str, Any] = {
        "file_name": path.name,
        "file_size_bytes": path.stat().st_size,
        "file_type": mime,
        "image_format": None,
        "image_mode": None,
        "image_size": None,
        "created_date": None,
        "modified_date": None,
        "camera_make": None,
        "camera_model": None,
        "software": None,
        "gps_info": None,
        "raw_exif": {},
        "extraction_errors": [],
    }

    try:
        img = Image.open(file_path)
        result["image_format"] = img.format
        result["image_mode"] = img.mode
        result["image_size"] = f"{img.width}x{img.height}"

        exif_data = img._getexif() if hasattr(img, "_getexif") else None
        if exif_data:
            raw_exif = {}
            for tag_id, value in exif_data.items():
                tag = TAGS.get(tag_id, tag_id)
                try:
                    raw_exif[str(tag)] = str(value)
                except Exception:
                    pass
            result["raw_exif"] = raw_exif
            result["camera_make"] = raw_exif.get("Make")
            result["camera_model"] = raw_exif.get("Model")
            result["software"] = raw_exif.get("Software")
            result["created_date"] = raw_exif.get("DateTimeOriginal") or raw_exif.get("DateTime")
            result["modified_date"] = raw_exif.get("DateTime")
    except Exception as e:
        result["extraction_errors"].append(str(e))

    return result


def extract_docx_metadata(file_path: str) -> dict[str, Any]:
    """Extract metadata from a DOCX file."""
    from docx import Document

    path = Path(file_path)
    result: dict[str, Any] = {
        "file_name": path.name,
        "file_size_bytes": path.stat().st_size,
        "file_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "created_date": None,
        "modified_date": None,
        "author": None,
        "last_modified_by": None,
        "title": None,
        "subject": None,
        "keywords": None,
        "revision": None,
        "raw_metadata": {},
        "extraction_errors": [],
    }

    try:
        doc = Document(file_path)
        cp = doc.core_properties
        result["created_date"] = cp.created.isoformat() if cp.created else None
        result["modified_date"] = cp.modified.isoformat() if cp.modified else None
        result["author"] = cp.author
        result["last_modified_by"] = cp.last_modified_by
        result["title"] = cp.title
        result["subject"] = cp.subject
        result["keywords"] = cp.keywords
        result["revision"] = cp.revision
        result["raw_metadata"] = {
            "created": str(cp.created),
            "modified": str(cp.modified),
            "author": cp.author,
            "last_modified_by": cp.last_modified_by,
            "title": cp.title,
            "subject": cp.subject,
            "keywords": cp.keywords,
            "revision": str(cp.revision),
        }
    except Exception as e:
        result["extraction_errors"].append(str(e))

    return result


def extract_metadata(file_path: str) -> dict[str, Any]:
    """Route to the correct extractor based on file extension."""
    suffix = Path(file_path).suffix.lower()
    if suffix == ".pdf":
        return extract_pdf_metadata(file_path)
    elif suffix in (".jpg", ".jpeg", ".png"):
        return extract_image_metadata(file_path)
    elif suffix == ".docx":
        return extract_docx_metadata(file_path)
    else:
        raise ValueError(f"Unsupported file type: {suffix}")
