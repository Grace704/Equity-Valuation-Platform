import math
import os
import sys

import pandas as pd

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
import price_statistics as stats


def test_up_50_then_down_50_is_a_loss():
    # 100 -> 150 -> 75: the average return is 0, but you lost 25%
    prices = pd.DataFrame({"Close": [100, 150, 75]})
    returns = stats.calculate_daily_returns(prices)
    result = stats.calculate_annalized_return(returns, trading_days=2)
    assert math.isclose(result, -0.25)
