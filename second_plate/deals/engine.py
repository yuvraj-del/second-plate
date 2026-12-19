"""Turn predicted leftovers into deals, and pick the right deal for each subscriber."""
import math

from second_plate.data.generate import RESTAURANTS

MIN_SURPLUS = 5  # meals; below this a deal is not worth a message

PLACES = {rid: {"restaurant": name, "cuisine": cuisine, "latitude": lat, "longitude": lon,
                "diets": {item: diets for item, (_, _, diets) in items.items()}}
          for rid, name, cuisine, lat, lon, items in RESTAURANTS}


def discount_for(hours_to_close):
    """30% off with six or more hours left, rising steadily to 60% at close."""
    return round(0.60 - 0.30 * min(max(hours_to_close, 0), 6) / 6, 2)


def make_deals(predictions, now, close):
    """One deal per item whose predicted surplus is big enough."""
    if now >= close:
        return []
    discount = discount_for((close - now).total_seconds() / 3600)
    deals = []
    for row in predictions.to_dict("records"):
        meals = math.floor(row["predicted_leftover"])
        if meals < MIN_SURPLUS:
            continue
        place = PLACES[row["restaurant_id"]]
        deals.append({
            "restaurant_id": row["restaurant_id"], "restaurant": place["restaurant"],
            "cuisine": place["cuisine"], "latitude": place["latitude"],
            "longitude": place["longitude"], "item": row["item"],
            "diets": place["diets"][row["item"]], "original_price": row["price"],
            "deal_price": round(row["price"] * (1 - discount), 2), "discount": discount,
            "meals_available": meals, "pickup_until": close.isoformat(),
        })
    return deals


def miles_between(lat1, lon1, lat2, lon2):
    """Great-circle distance (haversine formula)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2)
    return 3958.8 * 2 * math.asin(math.sqrt(a))


def best_deal_for(subscriber, deals):
    """The one deal to send: favorite cuisine first, then nearest, then most meals left.

    One message per person per run, so a busy day does not turn into spam.
    """
    matches = []
    for deal in deals:
        miles = miles_between(subscriber["latitude"], subscriber["longitude"],
                              deal["latitude"], deal["longitude"])
        if miles > subscriber["deal_radius_miles"]:
            continue
        if subscriber["diet"] and subscriber["diet"] not in deal["diets"]:
            continue
        favorite = deal["cuisine"] in subscriber["favorite_cuisines"]
        matches.append(((not favorite, miles, -deal["meals_available"]), deal))
    return min(matches, key=lambda m: m[0])[1] if matches else None
