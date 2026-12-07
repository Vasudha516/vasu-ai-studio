"""Heuristic claim checker for insurance scripts (pure Python, no Django).

It flags sentences containing numbers, money, guarantees, returns, tax claims or plan names that do NOT
appear in the approved source material the agent supplied. It is a helpful safety net, not a legal
review: a human must still check every script before publishing.
"""
import re

PATTERNS = [
    (r"\d+(?:\.\d+)?\s*%", "contains a percentage"),
    (r"(?:₹|rs\.?|inr|rupees?)\s*[\d,]+(?:\.\d+)?(?:\s*(?:lakhs?|crores?|thousand))?", "contains a rupee amount"),
    (r"\b\d[\d,]*\s*(?:lakhs?|crores?)\b", "contains an amount"),
    (r"\bguarantee[sd]?\b|\bassured\b|\bsure[- ]shot\b|\brisk[- ]free\b|హామీ", "uses guarantee/assurance wording"),
    (r"\b(?:returns?|bonus(?:es)?|maturity|sum assured|premium|payout|pension)\b", "makes a benefit/return/premium statement"),
    (r"\btax[- ]?(?:free|benefit|saving|exempt)\w*", "makes a tax claim"),
    (r"\b(?:jeevan|bima|dhan|amulya|anand|umang|akshay|saral|tech[- ]term|new endowment|money back)\s*\w*", "names a specific plan"),
    (r"\b(?:no\.?|number|plan)\s*\d{3}\b", "mentions a plan number"),
    (r"\b(?:best|number one|no\.?\s*1|highest|lowest)\b", "makes a superlative claim"),
]
COMPILED = [(re.compile(p, re.IGNORECASE), reason) for p, reason in PATTERNS]


def _norm(s):
    return re.sub(r"\s+", " ", s.lower()).strip()


def flag_claims(text, source_material=""):
    """Return a list of {"match": str, "reason": str} for claims not found in the source material."""
    source = _norm(source_material or "")
    flags, seen = [], set()
    for regex, reason in COMPILED:
        for m in regex.finditer(text or ""):
            snippet = _norm(m.group(0))
            if not snippet or (snippet, reason) in seen:
                continue
            seen.add((snippet, reason))
            if source and snippet in source:
                continue  # supported by the approved material
            flags.append({"match": m.group(0).strip(), "reason": reason})
    return flags


def review_note(flags):
    if not flags:
        return ""
    return "Please verify: " + "; ".join(f"“{f['match']}” ({f['reason']})" for f in flags[:6])
