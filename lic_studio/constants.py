"""LIC Business Studio constants.

This platform is an independent tool. It is NOT affiliated with, endorsed by or operated by
Life Insurance Corporation of India. Agents must use only approved material.
"""

CATEGORIES = [
    ("policy_ad", "LIC policy advertisement"),
    ("awareness", "Insurance awareness video"),
    ("agent_intro", "Agent introduction video"),
    ("family_protection", "Family protection awareness"),
    ("education", "Life insurance education"),
    ("customer_awareness", "Customer awareness video"),
    ("retirement", "Retirement planning education"),
    ("child_future", "Child future planning education"),
    ("promo", "Promotional video"),
    ("corporate", "Professional corporate video"),
]

LENGTHS = [
    (30, "Short promo (~30 sec)"),
    (60, "Short (~1 min)"),
    (180, "Medium (~3 min)"),
    (360, "Long-form (~6 min)"),
]

DEFAULT_DISCLAIMER = "Independent agent video. Not an official LIC publication. Insurance is subject to policy terms."
