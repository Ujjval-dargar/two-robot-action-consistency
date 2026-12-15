from dataclasses import replace
import numpy as np
import pytest

from mrac.model import GridModel, HistoryLedger, Observation
from mrac.algorithms import Settings, verify, exhaustive_space, sampled_space
from mrac.improved import make_count_space, count_batches, cached_sample_space
from mrac.simulation import run_episode


def fixture(seed, gap=6):
    rng = np.random.default_rng(seed)
    model = GridModel(3, 3)
    ledger = HistoryLedger(rng.uniform(.05, .95, model.cells), (1, 7))
    for time in range(gap):
        for robot in range(2):
            ledger.add(Observation(time, robot, int(rng.choice([0, 2, 3, 4, 8])), int(rng.integers(2))))
    return model, ledger


@pytest.mark.parametrize('seed', range(12))
def test_reduced_mass_matches_full_sequence_enumeration(seed):
    model, ledger = fixture(seed)
    # Include partial communication inside a missing window.
    ledger.share(0, model, count=2)
    view = ledger.view(seed % 2)
    actions = model.actions(view.positions)
    candidate = int(model.winners(view.belief(model), actions)[0])
    for owner in (0, 1):
        exact = exhaustive_space(model, view, owner, actions, candidate, Settings())
        space = make_count_space(model, view.common, view.missing[owner], actions)
        mass = np.zeros(len(actions))
        for _, beliefs, probs in count_batches(view.common, space, 3, 10000):
            mass += np.bincount(model.winners(beliefs, actions), weights=probs, minlength=len(actions))
        assert mass.sum() == pytest.approx(1., abs=1e-12)
        assert mass == pytest.approx(exact.support, abs=1e-11)
    for delta in [.01, .05, .3, .8]:
        settings = Settings(delta=delta, good=delta/2, exact_batch=3)
        brute = verify(model, view, 'risk', settings)
        reduced = verify(model, view, 'riskcount', settings)
        assert reduced.status == brute.status
        for method in ('hybridpac', 'hybridsprt'):
            hybrid = verify(model, view, method, replace(settings, hybrid_exact_states=10000))
            assert hybrid.status == brute.status


def test_irrelevant_long_history_reduces_to_one_state_per_space():
    model = GridModel()
    ledger = HistoryLedger(np.full(25, .5), (0, 24))
    for time in range(200):
        for robot in (0, 1):
            ledger.add(Observation(time, robot, 12, time % 2))
    for method in ('riskcount', 'hybridpac', 'hybridsprt'):
        result = verify(model, ledger.view(0), method)
        assert result.status == 'accept'
        assert result.evaluations == 2
        assert all(r.relevant_slots == 0 and r.state_count == 1 for r in result.spaces.values())


@pytest.mark.parametrize('seed', range(8))
def test_cached_draws_preserve_uncached_statistical_decisions(seed):
    model, ledger = fixture(seed, gap=8)
    view = ledger.view(0)
    actions = model.actions(view.positions)
    candidate = int(model.winners(view.belief(model), actions)[0])
    settings = Settings(sample_batch=16)
    for owner in (0, 1):
        space = make_count_space(model, view.common, view.missing[owner], actions)
        if not space.slots:
            continue
        missing = list(view.missing); missing[owner] = space.slots
        pruned_view = replace(view, missing=tuple(missing))
        for sequential in (False, True):
            a = sampled_space(model, pruned_view, owner, actions, candidate, settings,
                              np.random.default_rng(seed), sequential)
            b = cached_sample_space(model, view, actions, candidate, settings,
                                    np.random.default_rng(seed), space, sequential)
            assert (a.status, a.used) == (b.status, b.used)
            assert b.draws == a.evaluated
            assert b.evaluated <= a.evaluated


def test_duplicate_samples_keep_probability_weight_and_reduce_computation():
    model = GridModel(2, 2)
    ledger = HistoryLedger(np.array([.9, .1, .5, .7]), (0, 3))
    ledger.add(Observation(0, 0, 1, 1))
    view = ledger.view(0)
    actions = model.actions(view.positions)
    space = make_count_space(model, view.common, view.missing[0], actions)
    result = cached_sample_space(model, view, actions, 0, Settings(),
                                 np.random.default_rng(1), space, False)
    assert result.draws >= 16
    assert result.evaluated <= 2


def test_hybrids_do_not_access_other_robots_private_values():
    model, ledger = fixture(77)
    a = ledger.view(0)
    ledger.private[1] = [replace(o, value=1-o.value) for o in ledger.private[1]]
    b = ledger.view(0)
    for method in ('risk', 'riskcount', 'hybridpac', 'hybridsprt'):
        x = verify(model, a, method, Settings(hybrid_exact_states=0), seed=12)
        y = verify(model, b, method, Settings(hybrid_exact_states=0), seed=12)
        assert (x.candidate, x.status, x.evaluations, x.used_samples) == (y.candidate, y.status, y.evaluations, y.used_samples)


def test_small_mission_hybrids_match_exact_risk_policy():
    settings = Settings(hybrid_exact_states=65536)
    reference, rows = run_episode('riskcount_sync', 4, 30, settings=settings, trace=True)
    for policy in ('hybridpac_sync', 'hybridsprt_sync'):
        result, trace = run_episode(policy, 4, 30, settings=settings, trace=True)
        assert result['sampled_spaces'] == 0
        assert result['delivered_messages'] == reference['delivered_messages']
        assert result['average_entropy'] == reference['average_entropy']
        assert [(r['action0'], r['action1']) for r in trace] == [(r['action0'], r['action1']) for r in rows]


def test_uniform_ablation_cannot_silently_use_predictive_risk_rule():
    model, ledger = fixture(1)
    with pytest.raises(ValueError):
        verify(model, ledger.view(0), 'hybridpac', Settings(distribution='uniform'))

@pytest.mark.parametrize('blocked', [False, True])
def test_bundled_request_and_reply(monkeypatch, blocked):
    import mrac.simulation as sim
    from mrac.algorithms import Decision
    model, ledger = fixture(3, 2)
    monkeypatch.setattr(sim, 'verify', lambda m,v,*a: Decision(0, 'reject' if v.robot==0 else 'accept'))
    _, stats = sim.plan(model, ledger, 'hybridpac_bundle', Settings(), 4, 0, blocked)
    assert stats['attempted_messages'] == (1 if blocked else 2)
    assert stats['data_messages'] == (0 if blocked else 2)
    assert stats['control_messages'] == 0
    assert stats['records'] == (0 if blocked else 4)
    assert sum(map(len,ledger.private)) == (4 if blocked else 0)
