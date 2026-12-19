"""Thin wrapper over the Klaviyo REST API calls this project uses."""
import time

import httpx

MAX_TRIES = 4


class Klaviyo:
    def __init__(self, api_key, transport=None, sleep=time.sleep):
        self._sleep = sleep
        self._http = httpx.Client(
            base_url="https://a.klaviyo.com/api", transport=transport, timeout=15,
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

    def upsert_profile(self, email, properties, location=None):
        attributes = {"email": email, "properties": properties}
        if location:
            attributes["location"] = location
        self._post("/profile-import", {"data": {"type": "profile", "attributes": attributes}})

    def track(self, metric, email, properties, unique_id):
        """Record an event. Klaviyo ignores repeats of the same unique_id, so retries are safe."""
        self._post("/events", {"data": {"type": "event", "attributes": {
            "properties": properties, "unique_id": unique_id,
            "metric": {"data": {"type": "metric", "attributes": {"name": metric}}},
            "profile": {"data": {"type": "profile", "attributes": {"email": email}}}}}})
