from datetime import datetime

import pandas as pd

from second_plate.deals.engine import best_deal_for, discount_for, make_deals

NOW = datetime(2026, 12, 18, 14, 0)
CLOSE = datetime(2026, 12, 18, 21, 0)


def prediction(item="Pad Thai", left=10.7, rid="r1", price=12.0):
    return {"restaurant_id": rid, "item": item, "price": price, "predicted_leftover": left}


def subscriber(**changes):
    return {"latitude": 40.4237, "longitude": -86.9212, "deal_radius_miles": 2,
            "diet": None, "favorite_cuisines": [], **changes}


def deals(*rows):
    return make_deals(pd.DataFrame(rows), NOW, CLOSE)


def test_small_surplus_makes_no_deal():
    assert deals(prediction(left=2.0)) == []


def test_meals_offered_are_rounded_down_so_we_do_not_oversell():
    assert deals(prediction(left=10.7))[0]["meals_available"] == 10


def test_discount_grows_as_closing_time_nears():
    assert discount_for(7) < discount_for(3) < discount_for(0.5)


def test_no_deals_after_close():
    assert make_deals(pd.DataFrame([prediction()]), CLOSE, CLOSE) == []


def test_subscriber_outside_their_radius_gets_nothing():
    far = subscriber(latitude=41.0)
    assert best_deal_for(far, deals(prediction())) is None


def test_diet_is_respected():
    offered = deals(prediction("Pad Thai", 20), prediction("Tofu Basil Bowl", 10))
    assert best_deal_for(subscriber(diet="vegetarian"), offered)["item"] == "Tofu Basil Bowl"


def test_favorite_cuisine_beats_a_closer_restaurant():
    offered = deals(prediction("Pad Thai"), prediction("Bean Burrito", rid="r2"))
    fan = subscriber(favorite_cuisines=["mexican"])
    assert best_deal_for(fan, offered)["item"] == "Bean Burrito"
    assert best_deal_for(subscriber(), offered)["item"] == "Pad Thai"
