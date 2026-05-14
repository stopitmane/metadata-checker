"""
scorer.py — Risk scoring logic for metadata findings.

Design principles:
  - Weak signals alone (missing author, single editing tool) cannot produce High risk.
  - Multiple correlated findings compound the score.
  - Severity weights: High=40, Medium=20, Low=8
  - Confidence multiplies the severity contribution.
  - A "cluster bonus" is applied when 2+ findings share the same category.
  - Hard cap: if all findings are Low severity, max score is 45 (Medium at most).
"""

from __future__ import annotations
from typing import Any

SEVERITY_WEIGHT = {"High": 40, "Medium": 20, "Low": 8}

# Categories where clustering (2+ findings) adds extra weight
CLUSTER_BONUS = 12


def compute_score(findings: list[dict[str, Any]]) -> dict[str, Any]:
    if not findings:
        return {
            "score": 0,
            "risk_level": "Low",
            "score_breakdown": [],
            "summary": "No metadata anomalies were detected in this document.",
        }

    total = 0.0
    breakdown = []

    # Base contribution: severity × confidence
    for f in findings:
        weight = SEVERITY_WEIGHT.get(f["severity"], 8)
        contribution = weight * f["confidence"]
        total += contribution
        breakdown.append({
            "finding_id": f["id"],
            "title": f["title"],
            "severity": f["severity"],
            "confidence": f["confidence"],
            "base_contribution": round(contribution, 1),
        })

    # Cluster bonus: if a category has 2+ findings, add bonus once per category
    from collections import Counter
    category_counts = Counter(f.get("category", "other") for f in findings)
    cluster_bonus_total = 0.0
    clustered_categories = []
    for cat, count in category_counts.items():
        if count >= 2:
            # Skip "missing_fields" clusters — these should not drive high scores
            if cat != "missing_fields":
                cluster_bonus_total += CLUSTER_BONUS
                clustered_categories.append(cat)

    total += cluster_bonus_total

    # Hard cap: if all findings are Low severity, cap at 45
    severities = [f["severity"] for f in findings]
    if all(s == "Low" for s in severities):
        total = min(total, 45.0)

    # Cap at 100
    score = min(int(round(total)), 100)

    # Risk level thresholds
    if score <= 30:
        risk_level = "Low"
    elif score <= 65:
        risk_level = "Medium"
    else:
        risk_level = "High"

    summary = _build_summary(risk_level, findings, clustered_categories)

    return {
        "score": score,
        "risk_level": risk_level,
        "score_breakdown": breakdown,
        "cluster_bonus": round(cluster_bonus_total, 1),
        "clustered_categories": clustered_categories,
        "summary": summary,
    }


def _build_summary(risk_level: str, findings: list[dict], clusters: list[str]) -> str:
    count = len(findings)
    high = sum(1 for f in findings if f["severity"] == "High")
    medium = sum(1 for f in findings if f["severity"] == "Medium")

    if risk_level == "Low":
        if count == 0:
            return "No metadata anomalies were detected. The document's metadata appears consistent."
        return (
            f"The document shows {count} minor metadata observation(s), none of which individually "
            "suggest significant irregularity. These signals are weak and consistent with normal "
            "document handling workflows."
        )
    elif risk_level == "Medium":
        parts = []
        if high:
            parts.append(f"{high} notable finding(s)")
        if medium:
            parts.append(f"{medium} moderate finding(s)")
        finding_str = " and ".join(parts) if parts else f"{count} finding(s)"
        cluster_note = (
            f" Multiple signals cluster around: {', '.join(clusters)}."
            if clusters else ""
        )
        return (
            f"The document contains {finding_str} that may indicate post-creation modification "
            f"or non-standard processing.{cluster_note} These patterns warrant manual review, "
            "particularly if the document is part of a sensitive or high-value process. "
            "They do not confirm tampering."
        )
    else:  # High
        cluster_note = (
            f" Correlated signals found across: {', '.join(clusters)}."
            if clusters else ""
        )
        return (
            f"The document exhibits {count} metadata anomaly(ies), including {high} high-severity "
            f"finding(s).{cluster_note} These indicators are consistent with post-creation metadata "
            "alteration or document manipulation. Independent verification of this document's "
            "authenticity is recommended before relying on it in a formal or high-stakes context. "
            "Metadata findings alone are not conclusive proof of tampering."
        )


def recommended_action(risk_level: str, findings: list[dict]) -> str:
    if risk_level == "Low":
        return (
            "No immediate action required. The document metadata appears within normal parameters. "
            "Standard verification practices apply."
        )
    elif risk_level == "Medium":
        return (
            "Manual review is recommended, especially if this document is part of a high-value, "
            "legal, or sensitive workflow. Cross-reference with the document source and request "
            "additional verification if needed."
        )
    else:
        return (
            "Do not rely solely on this document without independent verification. "
            "Consider requesting the original file from the source, checking for digital signatures, "
            "or involving a qualified document examiner. Metadata anomalies identified here should "
            "be treated as indicators — not proof — of potential manipulation."
        )
