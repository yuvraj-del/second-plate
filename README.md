# Second Plate

[![Tests](https://github.com/yuvraj-del/second-plate/actions/workflows/tests.yml/badge.svg)](https://github.com/yuvraj-del/second-plate/actions/workflows/tests.yml)

**Helps restaurants sell today's surplus food before they close.** At 2 PM it predicts what each kitchen will have left, turns it into a same-day deal, and uses Klaviyo to tell nearby customers who want it.

![Running the forecast, claiming a meal and seeing the pickup code](docs/demo.gif)

**61% to 70% lower forecast error than assuming the same leftovers as last week**, across three simulated datasets. All data is synthetic, so this shows the method works, not how it would do at a real restaurant.

## How it works

1. **Forecast:** a gradient boosting model predicts leftover units from the weather, events, amount prepped and sales so far today.
2. **Deal:** items with at least 5 predicted leftovers get 30% off, rising to 60% at close.
3. **Match:** each customer gets at most one deal a day that fits their diet, distance and favorite cuisines.
4. **Message:** a Klaviyo event triggers the email. The customer claims the meal on a web page and gets a pickup code.

**Stack:** Python, scikit-learn, pandas, FastAPI, SQLite, Klaviyo API

Built for the Klaviyo Winter '27 Hackathon, Track 1 (Extend the platform).

## Run it locally

Needs Python 3.13. On Windows:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn second_plate.web.main:app
```

On macOS or Linux use `source .venv/bin/activate` and `cp`. Then open http://127.0.0.1:8000.

Click **Run 2 PM forecast** to see it work. The app runs without a Klaviyo key, but no messages go out. Run the 32 tests with `pytest`.

---

# Details

## The problem

US foodservice generated 12.5 million tons of surplus food in 2024, worth $156 billion
([ReFED](https://refed.org/uploads/by-sector-foodservice-1.pdf)). Much of that is left on plates.
Second Plate goes after the part a restaurant can still sell: food that was prepped but not ordered.

By the time a restaurant knows what is left over, it is closing and too late to sell it. Staff
are too busy in the afternoon to estimate leftovers and message customers by hand. A forecast
gives them several hours to sell that food, and customers get a cheaper meal.

## The full pipeline

1. **Forecast.** A gradient boosting model predicts leftover units per item from the weekday,
   weather, events, amount prepped, sales so far today and the last week's results.
2. **Deal.** Items with at least 5 predicted leftovers become deals. The discount is 30% with
   six or more hours to close and rises to 60% at close.
3. **Match.** Each subscriber gets at most one deal per day: within their chosen distance,
   suitable for their diet, favorite cuisines first, then nearest.
4. **Message.** The app sends Klaviyo a `Surplus Deal Available` event for each match. A
   Klaviyo flow turns the event into an email.
5. **Claim.** The customer claims on a web page. The app sends a `Deal Claimed` event and
   updates `meals_saved` on their Klaviyo profile.
6. **Pickup.** The claim page shows a pickup code, and the same code appears in the console so
   staff can check it.

Offers and claims are saved locally before they go to Klaviyo. If Klaviyo is unreachable, the
next forecast run sends whatever is still waiting, using the same event ID each time.

## Forecast accuracy

Average error in units per item, tested on the latest 21 days after training on earlier days
only. The baseline guesses the same leftovers as the same weekday last week.

| Data seed | Model | Baseline |
|---|---|---|
| 7 | 3.29 | 8.61 |
| 8 | 2.67 | 8.94 |
| 9 | 3.18 | 8.21 |

All data is synthetic, so these numbers show that the method works on simulated demand. They
are not evidence of accuracy at a real restaurant.

Reproduce with `python -m second_plate.model.forecast`.

## Connect Klaviyo

1. In a Klaviyo **test account**, create a private API key with the `events:write` and
   `profiles:write` scopes.
2. Put the key and your own email address in `.env`.
3. Run `python -m second_plate.klaviyo.sync` to create the subscriber profiles.
4. Restart the app and run the forecast once, so the `Surplus Deal Available` metric exists.
5. Build the email flow below and set it live.
6. Offers already sent today will not trigger the new flow. Stop the app, delete
   `second_plate.db`, start the app and run the forecast again. The email should arrive
   within a minute or so; check spam, because a Gmail sender address is often filtered.

Claim links use `BASE_URL`, which is your own machine by default, so open the email there.

### The Klaviyo flow

| Setting | Value |
|---|---|
| Trigger | Metric `Surplus Deal Available`, re-entry allowed |
| Profile filter | `demo_recipient` is true, so only your own inbox is emailed |
| Step | One email, no delay, "Skip recently emailed profiles" off |
| Subject | `{{ event.items.0 }} for {% currency_format event.deal_price %} at {{ event.restaurant }}` |
| Content | One HTML block holding [second_plate/klaviyo/email.html](second_plate/klaviyo/email.html), above the default footer |

The 24 fake subscribers have an ID and a name but no email address, so they cannot be emailed.
Klaviyo accepts events for `@example.com` addresses but silently drops them, so those do not
work as test data.

Each person is messaged once a day. To start over, stop the app and delete `second_plate.db`.
That also deletes the totals and any claims still waiting to reach Klaviyo.
The console has no login, so keep it on your own machine.

## Third-party materials

All code in this repository was written for this project during the challenge period. It uses:

| Material | Use | License |
|---|---|---|
| [Klaviyo REST API](https://developers.klaviyo.com/) | Profiles, events and the email flow | Klaviyo terms |
| FastAPI, Uvicorn, Jinja2, python-multipart | Web app and pages | MIT, BSD-3-Clause, BSD-3-Clause, Apache-2.0 |
| pandas, scikit-learn | Synthetic data and the forecast model | BSD-3-Clause |
| httpx, python-dotenv | Klaviyo calls and settings | BSD-3-Clause |
| pytest | Tests | MIT |
| [ReFED fact sheet](https://refed.org/uploads/by-sector-foodservice-1.pdf) | The food waste figure above | Cited, not copied |
| Claude Code (Anthropic), CodeRabbit | AI tools, see below | Tool output only |

The restaurants, menus, sales and customers are synthetic, made by `second_plate/data`.

## How AI was used

Claude Code helped write the code, tests and this README. CodeRabbit reviewed the changes. The
forecast itself is a scikit-learn model, not a language model.
