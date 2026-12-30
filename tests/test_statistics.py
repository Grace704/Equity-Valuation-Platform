import importlib.util
import math
import os

import pandas as pd

# Python has its own module called "statistics", so load ours by its file path.
path = os.path.join(os.path.dirname(__file__), "..", "src", "statistics.py")
spec = importlib.util.spec_from_file_location("project_statistics", path)
stats = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stats)


def test_up_50_then_down_50_is_a_loss():
    # 100 -> 150 -> 75: the average return is 0, but you lost 25%
    prices = pd.DataFrame({"Close": [100, 150, 75]})
    returns = stats.calculate_daily_returns(prices)
    result = stats.calculate_annalized_return(returns, trading_days=2)
    assert math.isclose(result, -0.25)
