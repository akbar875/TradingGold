import numpy as np
import pytest
from scripts.research_scalping import HORIZON, LOOKBACK, samples


@pytest.mark.parametrize("change", [1, -1, 0])
def test_research_labels_and_outcomes_pay_the_spread(change: int) -> None:
    minutes = {}
    for minute in range(LOOKBACK + HORIZON + 5):
        midpoint = 3700 + minute * change
        minutes[minute] = [midpoint, midpoint, midpoint - 0.1, midpoint + 0.1]

    _, labels, times, sells, buys = samples(minutes)

    assert times[0] == LOOKBACK
    assert (labels == change).all()
    np.testing.assert_allclose(buys, HORIZON * change - 0.2)
    np.testing.assert_allclose(sells, -HORIZON * change - 0.2)
