"""Predict units left at close from what is known at the 2 PM cutoff."""
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor

ITEM = ["restaurant_id", "item"]
FEATURES = ["weekday", "temp_f", "rain", "event", "prepped", "sold_by_cutoff",
            "on_hand", "sold_share", "recent_leftover", "recent_sold"]


def add_features(df):
    """Add model inputs. History columns are shifted, so a day never sees its own result."""
    df = df.sort_values("date", kind="stable")
    out = df.assign(
        weekday=df["date"].dt.day_of_week,
        on_hand=df["prepped"] - df["sold_by_cutoff"],
        sold_share=df["sold_by_cutoff"] / df["prepped"],
        sold=df["prepped"] - df["leftover"],
    )
    by_item = out.groupby(ITEM)
    out["recent_leftover"] = by_item["leftover"].transform(lambda s: s.shift().rolling(7).mean())
    out["recent_sold"] = by_item["sold"].transform(lambda s: s.shift().rolling(7).mean())
    out["last_week_leftover"] = by_item["leftover"].shift(7)
    return out.drop(columns=["sold", "leftover"]).sort_index()


def train(history):
    X = add_features(history)[FEATURES].dropna()  # drops each item's first week
    model = GradientBoostingRegressor(n_estimators=150, max_depth=3, learning_rate=0.05,
                                      subsample=0.8, random_state=0)
    return model.fit(X, history.loc[X.index, "leftover"])


def _predict_rows(model, rows):
    guess = pd.Series(model.predict(rows[FEATURES]), index=rows.index)
    return rows.assign(predicted_leftover=guess.clip(0, rows["on_hand"]))


def predict(model, history, date):
    """Rows for `date` with a predicted_leftover column. Needs 7 earlier days in `history`."""
    rows = add_features(history)
    return _predict_rows(model, rows[rows["date"] == pd.Timestamp(date)])


def evaluate(history, test_days=21):
    """Mean absolute error on the most recent days, after training only on earlier ones."""
    cutoff = history["date"].max() - pd.Timedelta(days=test_days)
    model = train(history[history["date"] <= cutoff])
    rows = add_features(history)
    rows = _predict_rows(model, rows[rows["date"] > cutoff])
    actual = history.loc[rows.index, "leftover"]
    return {
        "model_mae": float((rows["predicted_leftover"] - actual).abs().mean()),
        "baseline_mae": float((rows["last_week_leftover"] - actual).abs().mean()),
        "test_rows": len(rows),
    }


if __name__ == "__main__":
    from second_plate.data.generate import generate

    for seed in (7, 8, 9):
        s = evaluate(generate(seed=seed))
        print(f"seed {seed}: model MAE {s['model_mae']:.2f}, "
              f"last-week baseline {s['baseline_mae']:.2f}, n={s['test_rows']}")
