import json

import httpx
import pytest

from second_plate.klaviyo.client import Klaviyo


def client(handler, waits=None):
    """Real client over a fake network, so the actual request is what gets checked."""
    sleep = waits.append if waits is not None else (lambda s: None)
    return Klaviyo("pk_test", transport=httpx.MockTransport(handler), sleep=sleep)


def test_event_request_matches_klaviyo_format():
    seen = []
    client(lambda r: seen.append(r) or httpx.Response(202)).track(
        "Deal Claimed", "a@example.com", {"item": "Pad Thai"}, unique_id="claim-1")
    request = seen[0]
    assert str(request.url) == "https://a.klaviyo.com/api/events"
    assert request.headers["Authorization"] == "Klaviyo-API-Key pk_test"
    assert request.headers["revision"] == "2026-10-15"
    assert request.headers["content-type"] == "application/vnd.api+json"
    event = json.loads(request.content)["data"]["attributes"]
    assert event["unique_id"] == "claim-1"
    assert event["properties"] == {"item": "Pad Thai"}
    assert event["metric"]["data"]["attributes"]["name"] == "Deal Claimed"
    assert event["profile"]["data"]["attributes"]["email"] == "a@example.com"


def test_profile_request_carries_location_and_properties():
    seen = []
    client(lambda r: seen.append(r) or httpx.Response(201)).upsert_profile(
        "a@example.com", {"diet": "halal"}, location={"zip": "47906"})
    assert str(seen[0].url) == "https://a.klaviyo.com/api/profile-import"
    attrs = json.loads(seen[0].content)["data"]["attributes"]
    assert attrs == {"email": "a@example.com", "location": {"zip": "47906"},
                     "properties": {"diet": "halal"}}


def test_person_without_an_email_is_identified_by_id():
    seen = []
    k = client(lambda r: seen.append(json.loads(r.content)["data"]["attributes"])
               or httpx.Response(202))
    k.track("Deal Claimed", "demo-ava", {}, unique_id="x")
    k.upsert_profile("demo-ava", {"diet": None}, first_name="Ava")
    assert seen[0]["profile"]["data"]["attributes"] == {"external_id": "demo-ava"}
    assert seen[1] == {"external_id": "demo-ava", "first_name": "Ava",
                       "properties": {"diet": None}}


def test_rate_limited_request_waits_as_told_then_retries():
    replies = [httpx.Response(429, headers={"Retry-After": "3"}), httpx.Response(202)]
    waits = []
    client(lambda r: replies.pop(0), waits).track("M", "a@example.com", {}, unique_id="x")
    assert waits == [3.0]
    assert replies == []


def test_gives_up_after_repeated_rate_limits():
    calls = []
    with pytest.raises(httpx.HTTPStatusError):
        client(lambda r: calls.append(r) or httpx.Response(429)).track(
            "M", "a@example.com", {}, unique_id="x")
    assert len(calls) == 4


def test_rejected_request_raises_instead_of_passing_silently():
    with pytest.raises(httpx.HTTPStatusError):
        client(lambda r: httpx.Response(403)).track("M", "a@example.com", {}, unique_id="x")
