"""Restaurant console and customer claim page.

ponytail: the console has no login, so run it on localhost only; add auth before hosting it.
"""
import logging
from datetime import date, datetime, time
from pathlib import Path
from threading import Lock

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from second_plate.config import DEMO_EMAIL
from second_plate.data.generate import generate
from second_plate.data.subscribers import subscribers
from second_plate.deals.engine import best_deal_for, make_deals
from second_plate.klaviyo.sync import send_claims, send_offers
from second_plate.model.forecast import predict, train

log = logging.getLogger("second_plate")
templates = Jinja2Templates(Path(__file__).parent / "templates")
CUTOFF, CLOSE = time(14), time(21)


def run_forecast(day):
    """Today's 2 PM predictions, from a model trained on the 90 days before."""
    # ponytail: the clock is simulated as 2 PM so the demo works at any hour
    history = generate(days=91, end=day)
    today = history["date"].max()
    return predict(train(history[history["date"] < today]), history, today)


def create_app(store, klaviyo, base_url):
    app = FastAPI(title="Second Plate")
    sync_lock = Lock()  # one sync at a time, so an older meals_saved never overwrites a newer one

    def sync(*steps):
        """Run Klaviyo calls. A failure is logged, and the unsent work waits for the next run."""
        if klaviyo is None:
            return
        try:
            with sync_lock:
                for step in steps:
                    step()
        except httpx.HTTPError as error:
            log.warning("Klaviyo sync stopped, will retry on the next run: %s", error)

    @app.get("/")
    def console(request: Request):
        today = date.today()
        day = today.isoformat()
        people = {p["person"]: p["name"] for p in subscribers(DEMO_EMAIL)}
        offers = [{**o, "name": people.get(o["person"], "Subscriber")} for o in store.offers(day)]
        return templates.TemplateResponse(request, "console.html", {
            "today": today, "deals": store.deals(day), "offers": offers, "stats": store.stats(),
            "connected": klaviyo is not None,
            "waiting": len(store.unsent_offers(day)) + len(store.unsynced_claims())})

    @app.post("/forecast")
    def forecast():
        day = date.today()
        deals = make_deals(run_forecast(day), datetime.combine(day, CUTOFF),
                           datetime.combine(day, CLOSE))
        matched = [(p["person"], best_deal_for(p, deals)) for p in subscribers(DEMO_EMAIL)]
        store.save(day.isoformat(), deals, [(person, deal) for person, deal in matched if deal])
        sync(lambda: send_offers(klaviyo, store, base_url, day.isoformat()),
             lambda: send_claims(klaviyo, store))
        return RedirectResponse("/", status_code=303)

    def claim_page(request, token):
        offer = store.offer(token)
        return templates.TemplateResponse(request, "claim.html", {
            "offer": offer, "expired": offer["day"] != date.today().isoformat(),
            "pickup": datetime.fromisoformat(offer["pickup_until"])})

    def require_offer(token):
        if store.offer(token) is None:
            raise HTTPException(404, "This deal link is not valid.")

    @app.get("/claim/{token}")
    def view_claim(request: Request, token: str):
        require_offer(token)
        return claim_page(request, token)

    @app.post("/claim/{token}")
    def make_claim(request: Request, token: str):
        require_offer(token)
        store.claim(token, date.today().isoformat())
        sync(lambda: send_claims(klaviyo, store))
        return claim_page(request, token)

    return app
