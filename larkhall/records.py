import re
from email import policy
from email.parser import BytesParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ENQUIRY = Path("this-week/larkhall/email/2026-12-01_1830_fwd_steamline_supply.eml")
MONTHLY_KG = 1400
PILGRIM_INVOICES = (
    ("LCR-1261", "21 November 2026", (("Winter Star Christmas Blend", 57), ("Brazil Cerrado Single Origin", 27))),
    ("LCR-1275", "27 November 2026", (("Night Bus Dark Roast", 57), ("Colombia Huila Single Origin", 27))),
)


def read_enquiry():
    forwarded = BytesParser(policy=policy.default).parsebytes((ROOT / ENQUIRY).read_bytes())
    maya_note, separator, original = forwarded.get_content().partition(
        "---------- Forwarded message ---------"
    )
    if not separator:
        raise ValueError("The original message could not be separated from Maya’s forward.")
    return maya_note.strip(), original.strip()


def delivery_frequency(text):
    intervals = {
        "daily": ("Daily", 1), "every day": ("Daily", 1),
        "weekly": ("Weekly", 7), "every week": ("Weekly", 7),
        "fortnightly": ("Fortnightly", 14), "every two weeks": ("Fortnightly", 14),
        "monthly": ("Monthly", None), "every month": ("Monthly", None),
        "one-off": ("One-off", None), "one delivery only": ("One-off", None),
    }
    options = {}
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text.strip()):
        if re.search(r"\b(?:not|never|instead of|no longer)\b|\?", sentence, re.I):
            continue
        for mention in re.finditer(
            r"\b(?:deliver(?:y|ies|ed)\s+(?:would be |are |will be )?(daily|weekly|fortnightly|monthly|every day|every week|every two weeks|every month)"
            r"|(daily|weekly|fortnightly|monthly|one-off)\s+deliver(?:y|ies)|(one delivery only))\b",
            sentence, re.I,
        ):
            name, interval = intervals[next(group.lower() for group in mention.groups() if group)]
            options.setdefault(name, {"frequency": name, "interval": interval, "quote": mention[0]})
    return next(iter(options.values())) if len(options) == 1 else None
