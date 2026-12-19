"""Send profiles, deal offers and claims to Klaviyo.

Offers and claims are saved locally first and marked once Klaviyo accepts them, so
anything that fails is picked up by the next call.
"""
from second_plate.data.subscribers import subscribers


def seed_profiles(klaviyo, people):
    for p in people:
        klaviyo.upsert_profile(
            p["person"],
            {"deal_radius_miles": p["deal_radius_miles"], "diet": p["diet"],
             "favorite_cuisines": p["favorite_cuisines"],
             "demo_recipient": p["demo_recipient"]},  # the flow must filter on this
            location={"zip": p["zip"], "latitude": str(p["latitude"]),
                      "longitude": str(p["longitude"])},
            first_name=None if p["demo_recipient"] else p["name"])


def _properties(offer):
    return {"restaurant": offer["restaurant"], "items": [offer["item"]],
            "original_price": offer["original_price"], "deal_price": offer["deal_price"],
            "pickup_until": offer["pickup_until"]}


def send_offers(klaviyo, store, base_url, day):
    """Send the day's waiting offers. Older ones are past pickup, so they are never sent."""
    for offer in store.unsent_offers(day):
        klaviyo.track("Surplus Deal Available", offer["person"], {
            **_properties(offer), "meals_available": offer["meals_left"],
            "claim_url": f"{base_url}/claim/{offer['token']}",
        }, unique_id=f"offer-{offer['token']}")
        store.mark_sent(offer["token"])


def send_claims(klaviyo, store):
    for offer in store.unsynced_claims():
        klaviyo.track("Deal Claimed", offer["person"], _properties(offer),
                      unique_id=f"claim-{offer['token']}")
        klaviyo.upsert_profile(offer["person"],
                               {"meals_saved": store.meals_saved_by(offer["person"])})
        store.mark_claim_synced(offer["token"])


if __name__ == "__main__":
    from second_plate.config import DEMO_EMAIL, klaviyo_from_env

    klaviyo = klaviyo_from_env()
    if klaviyo is None:
        raise SystemExit("Set KLAVIYO_API_KEY in .env first (see .env.example).")
    people = subscribers(DEMO_EMAIL)
    seed_profiles(klaviyo, people)
    print(f"Seeded {len(people)} profiles.")
