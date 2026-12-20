"""Runs the whole app against a temp database and a fake Klaviyo network."""
import json
import re

import httpx
import pytest
from fastapi.testclient import TestClient

from second_plate.data.subscribers import subscribers
from second_plate.klaviyo.client import Klaviyo
from second_plate.klaviyo.sync import seed_profiles
from second_plate.store import Store
from second_plate.web.app import create_app


class FakeNetwork:
    def __init__(self):
        self.bodies, self.down = [], False

    def __call__(self, request):
        if self.down:
            return httpx.Response(500)
        self.bodies.append(json.loads(request.content)["data"])
        return httpx.Response(202)

    def events(self, metric):
        return [b["attributes"] for b in self.bodies if b["type"] == "event"
                and b["attributes"]["metric"]["data"]["attributes"]["name"] == metric]


@pytest.fixture
def net():
    return FakeNetwork()


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "test.db")


@pytest.fixture
def web(net, store):
    klaviyo = Klaviyo("pk_test", transport=httpx.MockTransport(net), sleep=lambda s: None)
    return TestClient(create_app(store, klaviyo, "http://testserver"))


def who(event):
    [(_, person)] = event["profile"]["data"]["attributes"].items()
    return person


def pickup_codes(page):
    return re.findall(r'class="code">([^<]*)<', page)


def first_claim_path(net):
    return net.events("Surplus Deal Available")[0]["properties"]["claim_url"].removeprefix(
        "http://testserver")


def test_forecast_sends_each_person_at_most_one_complete_deal(web, net):
    assert web.post("/forecast").status_code == 200
    sent = net.events("Surplus Deal Available")
    people = [who(e) for e in sent]
    assert sent and len(people) == len(set(people))
    assert {"restaurant", "items", "original_price", "deal_price", "pickup_until",
            "claim_url", "meals_available"} <= set(sent[0]["properties"])


def test_running_forecast_twice_does_not_message_people_again(web, net):
    web.post("/forecast")
    before = len(net.bodies)
    web.post("/forecast")
    assert len(net.bodies) == before


def test_messages_that_failed_to_send_go_out_on_the_next_run(web, net):
    net.down = True
    assert web.post("/forecast").status_code == 200
    net.down = False
    web.post("/forecast")
    assert net.events("Surplus Deal Available")


def test_opening_the_link_does_not_claim(web, net, store):
    web.post("/forecast")
    assert web.get(first_claim_path(net)).status_code == 200
    assert store.stats()["meals_saved"] == 0


def test_claim_is_recorded_once_and_sent_to_klaviyo(web, net, store):
    web.post("/forecast")
    path = first_claim_path(net)
    web.post(path)
    web.post(path)
    stats = store.stats()
    claimed = net.events("Deal Claimed")
    assert stats["meals_saved"] == 1 and len(claimed) == 1
    assert stats["money_recovered"] == claimed[0]["properties"]["deal_price"]
    profile = [b for b in net.bodies if b["type"] == "profile"][-1]["attributes"]
    assert profile["properties"]["meals_saved"] == 1


def test_pickup_code_appears_only_after_claiming_and_matches_the_console(web, net, store):
    web.post("/forecast")
    path = first_claim_path(net)
    code = path.removeprefix("/claim/")[:6].upper()
    assert pickup_codes(web.get(path).text) == []
    assert pickup_codes(web.get("/").text) == [""] * len(net.events("Surplus Deal Available"))
    assert pickup_codes(web.post(path).text) == [code]
    assert code in pickup_codes(web.get("/").text)


def test_claim_survives_klaviyo_outage(web, net, store):
    web.post("/forecast")
    path = first_claim_path(net)
    net.down = True
    assert web.post(path).status_code == 200
    assert store.stats()["meals_saved"] == 1
    net.down = False
    web.post("/forecast")
    assert len(net.events("Deal Claimed")) == 1


OLD_DAY = "2026-12-18"
DEAL = {"restaurant_id": "r1", "restaurant": "Demo Bistro", "item": "Pad Thai",
        "original_price": 12.0, "deal_price": 6.0, "meals_available": 1,
        "pickup_until": "2026-12-18T21:00:00"}


def test_cannot_claim_more_meals_than_exist(store):
    store.save(OLD_DAY, [DEAL], [("demo-a", DEAL), ("demo-b", DEAL)])
    first, second = [o["token"] for o in store.offers(OLD_DAY)]
    assert store.claim(first, OLD_DAY) == "claimed"
    assert store.claim(second, OLD_DAY) == "sold_out"
    assert store.stats()["meals_saved"] == 1


def test_offer_from_an_earlier_day_cannot_be_claimed(web, store):
    store.save(OLD_DAY, [DEAL], [("demo-a", DEAL)])
    path = f"/claim/{store.offers(OLD_DAY)[0]['token']}"
    assert "This deal has ended" in web.get(path).text
    assert "This deal has ended" in web.post(path).text
    assert store.stats()["meals_saved"] == 0


def test_offer_from_an_earlier_day_is_never_sent_late(web, net, store):
    store.save(OLD_DAY, [DEAL], [("demo-old", DEAL)])
    web.post("/forecast")
    people = [who(e) for e in net.events("Surplus Deal Available")]
    assert people and "demo-old" not in people


def test_unknown_claim_link_is_404(web):
    assert web.get("/claim/nope").status_code == 404
    assert web.post("/claim/nope").status_code == 404


def test_console_works_without_an_api_key(store):
    web = TestClient(create_app(store, None, "http://testserver"))
    page = web.post("/forecast").text
    assert "Klaviyo is not connected" in page
    assert re.search(r"/claim/\w+", page)


def test_only_the_developer_can_receive_email(net):
    people = subscribers("dev@mydomain.test")
    seed_profiles(Klaviyo("k", transport=httpx.MockTransport(net)), people)
    profiles = [b["attributes"] for b in net.bodies]
    assert 20 <= len(profiles) <= 50
    assert [p["email"] for p in profiles if "email" in p] == ["dev@mydomain.test"]
    assert [p["email"] for p in profiles if p["properties"]["demo_recipient"]] == ["dev@mydomain.test"]
    assert len({p.get("external_id") for p in profiles}) == len(profiles)
    assert all(isinstance(p["location"]["latitude"], str) for p in profiles)
