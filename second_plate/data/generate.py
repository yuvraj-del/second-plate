"""Synthetic restaurants and daily sales. Nothing here is real data."""
import numpy as np
import pandas as pd

# id, name, cuisine, latitude, longitude, {item: (price, typical daily demand, diets)}
RESTAURANTS = [
    ("r1", "Demo Bistro", "thai", 40.4237, -86.9212, {
        "Pad Thai": (12.0, 45, ["halal"]),
        "Green Curry": (13.0, 30, ["halal"]),
        "Tofu Basil Bowl": (11.0, 22, ["vegetarian", "vegan", "halal"])}),
    ("r2", "Sample Street Tacos", "mexican", 40.4259, -86.9081, {
        "Carnitas Plate": (11.5, 50, []),
        "Bean Burrito": (9.0, 38, ["vegetarian"]),
        "Chicken Bowl": (12.0, 42, ["halal"])}),
    ("r3", "Placeholder Pizza", "italian", 40.4167, -86.8929, {
        "Margherita Slice Box": (10.0, 60, ["vegetarian"]),
        "Baked Ziti": (11.0, 28, ["vegetarian"]),
        "Meatball Sub": (10.5, 34, [])}),
    ("r4", "Mockingbird Curry House", "indian", 40.4310, -86.9150, {
        "Chana Masala": (10.5, 32, ["vegetarian", "vegan", "halal"]),
        "Butter Chicken": (13.5, 48, ["halal"]),
        "Veg Biryani": (11.0, 30, ["vegetarian", "halal"])}),
]

WEEKDAY_DEMAND = np.array([0.85, 0.90, 0.95, 1.00, 1.25, 1.20, 0.90])  # Mon..Sun
END_DATE = "2026-12-18"  # fixed so the reported accuracy is reproducible


def generate(days=90, seed=7, end=END_DATE):
    """One row per restaurant, item and day.

    Surplus comes from a gap in knowledge: demand reacts to weather and events,
    but the kitchen preps from weekday habit plus a safety margin.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for date in pd.date_range(end=end, periods=days):
        season = 55 + 25 * np.cos(2 * np.pi * (date.day_of_year - 200) / 365)
        temp = season + rng.normal(0, 8)
        rain = rng.random() < 0.28
        event = rng.random() < 0.08
        weekday = WEEKDAY_DEMAND[date.day_of_week]
        weather = (0.75 if rain else 1.0) * (0.88 if temp < 32 else 1.0)
        for rid, name, cuisine, _, _, items in RESTAURANTS:
            traffic = rng.normal(1, 0.10)  # shared by every item in the restaurant
            for item, (price, base, _) in items.items():
                expected = base * weekday * weather * traffic * (1.3 if event else 1.0)
                demand = rng.poisson(max(expected, 0))
                prepped = max(1, round(base * weekday * rng.normal(1.12, 0.08)))
                early = rng.binomial(demand, 0.55)  # share of demand before 2 PM
                sold = min(demand, prepped)
                rows.append({
                    "date": date, "restaurant_id": rid, "restaurant": name,
                    "cuisine": cuisine, "item": item, "price": price,
                    "temp_f": round(temp, 1), "rain": int(rain), "event": int(event),
                    "prepped": prepped, "sold_by_cutoff": min(early, prepped),
                    "leftover": prepped - sold,
                })
    return pd.DataFrame(rows)
