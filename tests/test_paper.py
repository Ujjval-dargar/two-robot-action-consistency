from mrac.model import GridModel
from mrac.simulation import run_episode
import pytest

@pytest.mark.parametrize("moves", [4, 8])
def test_selective_bundling(moves):
    result, trace = run_episode("exact_all", 2, 60, GridModel(moves=moves), trace=True)
    assert result["status"] == "complete"
    assert result["disagreements"] == 0
    assert all(0 <= t["data_messages"] <= 2 for t in trace)
    assert all(t["records"] >= t["data_messages"] for t in trace)
    assert sum(t["records"] for t in trace) == result["records"] <= 120
    assert any(t["records"] > t["data_messages"] for t in trace)
