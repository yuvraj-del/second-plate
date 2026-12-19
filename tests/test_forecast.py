import pandas as pd
import pytest

from second_plate.data.generate import generate
from second_plate.model.forecast import add_features, evaluate, predict, train


@pytest.fixture(scope="module")
def history():
    return generate(days=90, seed=7)


def test_same_seed_gives_same_data(history):
    pd.testing.assert_frame_equal(history, generate(days=90, seed=7))


def test_every_item_has_one_row_per_day(history):
    assert history.groupby(["restaurant_id", "item"])["date"].nunique().eq(90).all()
    assert not history.duplicated(["restaurant_id", "item", "date"]).any()


def test_units_are_physically_possible(history):
    assert (history["sold_by_cutoff"] >= 0).all()
    assert (history["leftover"] >= 0).all()
    assert (history["sold_by_cutoff"] + history["leftover"] <= history["prepped"]).all()


def test_features_do_not_use_the_days_own_outcome(history):
    """Changing the last day's leftovers must not change that day's features."""
    last = history["date"] == history["date"].max()
    changed = history.copy()
    changed.loc[last, "leftover"] = 0
    pd.testing.assert_frame_equal(
        add_features(history)[last], add_features(changed)[last]
    )


def test_model_beats_same_day_last_week_on_unseen_days(history):
    scores = evaluate(history, test_days=21)
    assert scores["model_mae"] < scores["baseline_mae"]


def test_prediction_stays_between_zero_and_units_still_on_hand(history):
    today = history["date"].max()
    model = train(history[history["date"] < today])
    result = predict(model, history, today)
    on_hand = result["prepped"] - result["sold_by_cutoff"]
    assert len(result) == (history["date"] == today).sum()
    assert (result["predicted_leftover"] >= 0).all()
    assert (result["predicted_leftover"] <= on_hand).all()
