"""Fake deal subscribers, plus the developer's own address when one is given."""
import numpy as np

NAMES = ["Ava", "Ben", "Chloe", "Dev", "Ella", "Finn", "Grace", "Hugo", "Iris", "Jack",
         "Kira", "Liam", "Maya", "Noah", "Olive", "Priya", "Quinn", "Rosa", "Sam", "Tara",
         "Uma", "Victor", "Wren", "Zane"]
CUISINES = ["thai", "mexican", "italian", "indian"]


def subscribers(demo_email=None):
    """Fake people get an ID and no email, so nothing can ever be emailed to them.

    (Klaviyo accepts events for @example.com addresses but silently drops them.)
    """
    rng = np.random.default_rng(11)
    people = [{
        "person": f"demo-{name.lower()}", "name": name, "zip": "47906",
        "latitude": round(float(rng.normal(40.425, 0.012)), 4),
        "longitude": round(float(rng.normal(-86.908, 0.015)), 4),
        "deal_radius_miles": int(rng.integers(1, 5)),
        "diet": [None, None, "vegetarian", "vegan", "halal"][rng.integers(5)],
        "favorite_cuisines": [str(c) for c in rng.choice(CUISINES, rng.integers(0, 3), replace=False)],
        "demo_recipient": False,
    } for name in NAMES]
    if demo_email:
        people.insert(0, {
            "person": demo_email, "name": "Demo inbox", "zip": "47906", "latitude": 40.4237,
            "longitude": -86.9212, "deal_radius_miles": 5, "diet": None,
            "favorite_cuisines": ["thai"], "demo_recipient": True})
    return people
