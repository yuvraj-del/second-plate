"""Thin wrapper over the Klaviyo REST API calls this project uses."""
import ssl
import time

import httpx

MAX_TRIES = 4


def _identity(person):
    """A person is an email address, or our own ID for someone who has no email."""
    return {"email" if "@" in person else "external_id": person}


class Klaviyo:
    def __init__(self, api_key, transport=None, sleep=time.sleep):
        self._sleep = sleep
        self._http = httpx.Client(
            base_url="https://a.klaviyo.com/api", transport=transport, timeout=15,
            # System certificates, so antivirus or office proxies that scan HTTPS still verify
            verify=ssl.create_default_context(),
            headers={"Authorization": f"Klaviyo-API-Key {api_key}", "revision": "2026-10-15",
                     "accept": "application/vnd.api+json",
                     "content-type": "application/vnd.api+json"})

    def _post(self, path, body):
        for attempt in range(MAX_TRIES):
            response = self._http.post(path, json=body)
            if response.status_code != 429 or attempt == MAX_TRIES - 1:
                break
            self._sleep(float(response.headers.get("Retry-After", 2 ** attempt)))
        response.raise_for_status()
        return response

    def upsert_profile(self, person, properties, location=None, first_name=None):
        attributes = {**_identity(person), "properties": properties}
        if first_name:
            attributes["first_name"] = first_name
        if location:
            attributes["location"] = location
        self._post("/profile-import", {"data": {"type": "profile", "attributes": attributes}})

    def track(self, metric, person, properties, unique_id):
        """Record an event. Klaviyo ignores repeats of the same unique_id, so retries are safe."""
        self._post("/events", {"data": {"type": "event", "attributes": {
            "properties": properties, "unique_id": unique_id,
            "metric": {"data": {"type": "metric", "attributes": {"name": metric}}},
            "profile": {"data": {"type": "profile", "attributes": _identity(person)}}}}})
