"""Planted sample study: 8 participants, 4 checkout tasks, known findings."""

from __future__ import annotations

import json

# participant, segment, then per task: outcome, seconds, errors, assists, satisfaction
_ROWS = [
    ("P01", "new", [("success", 52, 0, 0, 5), ("partial", 88, 2, 1, 2),
                    ("success", 118, 1, 0, 4), ("success", 34, 0, 0, 5)]),
    ("P02", "new", [("success", 64, 1, 0, 4), ("fail", 121, 3, 1, 1),
                    ("partial", 164, 3, 1, 2), ("success", 41, 0, 0, 4)]),
    ("P03", "returning", [("success", 38, 0, 0, 5), ("success", 39, 0, 0, 4),
                          ("success", 96, 0, 0, 5), ("success", 27, 0, 0, 5)]),
    ("P04", "new", [("partial", 97, 2, 1, 3), ("fail", 132, 2, 0, 1),
                    ("fail", 181, 4, 1, 1), ("partial", 58, 1, 0, 3)]),
    ("P05", "returning", [("success", 45, 0, 0, 4), ("partial", 76, 1, 1, 3),
                          ("success", 121, 2, 0, 3), ("success", 31, 0, 0, 4)]),
    ("P06", "new", [("success", 71, 1, 0, 3), ("success", 58, 1, 0, 3),
                    ("partial", 149, 3, 1, 2), ("fail", 84, 2, 0, 2)]),
    ("P07", "returning", [("success", 41, 0, 0, 5), ("partial", 69, 2, 0, 2),
                          ("success", 104, 1, 0, 4), ("success", 29, 0, 0, 5)]),
    ("P08", "new", [("fail", 118, 3, 1, 2), ("abandoned", 143, 2, 0, 1),
                    ("success", 132, 1, 0, 3), ("success", 38, 0, 0, 4)]),
]

_TASKS = ["find-product", "apply-promo", "checkout-pay", "track-order"]

_ISSUES = {
    ("P01", "apply-promo"): [("Promo code field hidden behind a link", 3)],
    ("P02", "apply-promo"): [("Promo code field hidden behind a link", 3)],
    ("P04", "apply-promo"): [("Promo field hidden", 4)],
    ("P05", "apply-promo"): [("Promo code field hidden behind a link", 2)],
    ("P08", "apply-promo"): [("Promo field hidden", 3)],
    ("P02", "checkout-pay"): [("Address form rejects valid postcode", 3)],
    ("P04", "checkout-pay"): [("Address form rejects valid postcode", 4)],
    ("P06", "checkout-pay"): [("Address form postcode error with no fix shown", 3)],
    ("P04", "track-order"): [("Delivery status label confusing", 2)],
    ("P06", "track-order"): [("Delivery status label confusing", 2)],
    ("P08", "find-product"): [("Search results slow to load", 2)],
    ("P04", "find-product"): [("Search results slow to load", 2)],
}

_QUOTES = {
    ("P01", "apply-promo"): ["I did not see where the promo code goes, it was hidden"],
    ("P04", "apply-promo"): ["I gave up looking for the discount box"],
    ("P02", "checkout-pay"): ["It kept saying my postcode was wrong, email me at sam@example.com"],
    ("P06", "track-order"): ["The label said dispatched but I could not tell if it shipped"],
    ("P08", "find-product"): ["Search was so slow I thought it had frozen"],
}

_NOTES = {
    ("P07", "apply-promo"): "Promo code field hidden, participant needed a hint.",
    ("P03", "checkout-pay"): "Smooth run, no hesitation at payment.",
}


def sample_study() -> dict:
    sessions = []
    for participant, segment, attempts in _ROWS:
        rows = []
        for task, (outcome, seconds, errors, assists, satisfaction) in zip(
                _TASKS, attempts):
            row = {
                "task": task, "outcome": outcome, "seconds": seconds,
                "errors": errors, "assists": assists,
                "satisfaction": satisfaction,
            }
            if (participant, task) in _ISSUES:
                row["issues"] = [{"title": title, "severity": severity}
                                 for title, severity in _ISSUES[(participant, task)]]
            if (participant, task) in _QUOTES:
                row["quotes"] = _QUOTES[(participant, task)]
            if (participant, task) in _NOTES:
                row["notes"] = _NOTES[(participant, task)]
            rows.append(row)
        sessions.append({"participant": participant, "segment": segment,
                         "attempts": rows})
    return {
        "study": {"name": "Checkout usability round 3", "product": "Shopfront"},
        "tasks": [
            {"id": "find-product", "name": "Find a product",
             "goal": "Find trail shoes under a set budget", "target_seconds": 60},
            {"id": "apply-promo", "name": "Apply a promo code",
             "goal": "Apply the WELCOME10 code", "target_seconds": 45},
            {"id": "checkout-pay", "name": "Check out and pay",
             "goal": "Complete checkout with a saved card", "target_seconds": 120},
            {"id": "track-order", "name": "Track the order",
             "goal": "Find the delivery date", "target_seconds": 45},
        ],
        "sessions": sessions,
    }


def sample_json() -> str:
    return json.dumps(sample_study(), indent=2)
