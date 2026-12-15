from itertools import product
import math
import numpy as np
import pytest

from mrac.model import GridModel, HistoryLedger, Observation, MissingSlot, LocalView, bayes_update, entropy
from mrac.spaces import exact_batches, reconstruct, sample_sequences, shared_rng
from mrac.algorithms import Settings, verify, exhaustive_space, bounded_relaxed_space, pac_budget, sampled_space
from mrac.simulation import run_episode, plan


def example(seed=1, gap=3):
    rng = np.random.default_rng(seed)
    m = GridModel(3, 3)
    ledger = HistoryLedger(rng.uniform(.1, .9, 9), (1, 7))
    for t in range(gap):
        for r in range(2):
            ledger.add(Observation(t, r, int(rng.integers(9)), int(rng.integers(2))))
    return m, ledger


def test_bayes_hand_calculation():
    p, probability = bayes_update(.5, 1, .8)
    assert p == pytest.approx(.8)
    assert probability == pytest.approx(.5)
    p, _ = bayes_update(p, 0, .8)
    assert p == pytest.approx(.5)


def test_information_objective_matches_brute_future_observations():
    m = GridModel(2, 2, .8)
    belief = np.array([.1, .3, .6, .9])
    actions = np.array([[0, 1], [2, 2], [3, 0]])
    for idx, (a, b) in enumerate(actions):
        slots = [MissingSlot(1, 0, a), MissingSlot(1, 1, b)]
        sequences = np.array(list(product([0, 1], repeat=2)))
        post, probs = reconstruct(belief, slots, sequences, m.accuracy)
        brute = -entropy(belief).sum() - np.dot(probs, entropy(post).sum(axis=1))
        assert m.objective(belief, actions)[0, idx] == pytest.approx(brute, abs=1e-12)


def test_sequence_probability_handles_repeated_cell_correlation():
    common = np.array([.5])
    slots = [MissingSlot(0, 0, 0), MissingSlot(1, 0, 0)]
    _, probs = reconstruct(common, slots, np.array([[0, 0], [0, 1], [1, 0], [1, 1]]), .9)
    assert probs == pytest.approx([.41, .09, .09, .41])
    draws = sample_sequences(common, slots, .9, 30000, np.random.default_rng(17))
    frequencies = np.bincount(draws[:, 0] * 2 + draws[:, 1], minlength=4) / len(draws)
    assert np.max(abs(frequencies - probs)) < .012


def test_shared_samples_have_batch_invariant_prefixes():
    m, ledger = example()
    view = ledger.view(0)
    slots = view.missing[1]
    r1, r2 = shared_rng(8, 2, 0, 1), shared_rng(8, 2, 0, 1)
    whole = sample_sequences(view.common, slots, m.accuracy, 50, r1)
    split = np.concatenate([sample_sequences(view.common, slots, m.accuracy, 7, r2),
                            sample_sequences(view.common, slots, m.accuracy, 43, r2)])
    assert np.array_equal(whole, split)


def test_partial_sharing_reconstructs_local_beliefs_without_duplicates():
    m, ledger = example()
    a = ledger.view(0).belief(m)
    sent = ledger.private[0][0]
    ledger.share(0, m, 1)
    assert np.allclose(a, ledger.view(0).belief(m))
    assert all(not hasattr(slot, "value") for slot in ledger.view(0).missing[1])
    with pytest.raises(ValueError):
        ledger.add(sent)
    ledger.synchronize(m)
    assert np.allclose(ledger.view(0).belief(m), ledger.view(1).belief(m))


@pytest.mark.parametrize("seed", range(12))
def test_simplification_matches_exact_relaxed_predicate(seed):
    m, ledger = example(seed, gap=4)
    for relaxation in (0., .05, .6):
        setting = Settings(relaxation=relaxation, exact_batch=1)
        for robot in range(2):
            v = ledger.view(robot)
            a = verify(m, v, "relaxed", setting)
            b = verify(m, v, "simp", setting)
            assert a.candidate == b.candidate
            assert a.status == b.status
            actions = m.actions(v.positions)
            for owner in b.spaces:
                exact = exhaustive_space(m, v, owner, actions, a.candidate, setting, True)
                partial = b.spaces[owner]
                assert np.all(partial.lower <= exact.support + 1e-12)
                assert np.all(partial.upper >= exact.support - 1e-12)


def test_pac_budget_and_exact_tail():
    assert pac_budget(.05, .05) == 74
    assert 2 * .95 ** pac_budget(.05, .05) < .05


class StreamModel:
    """Deterministic test double for an independently specified winner stream."""
    accuracy = .85
    def __init__(self, stream):
        self.stream = np.asarray(stream)
        self.offset = 0
    def winners(self, beliefs, actions):
        answer = self.stream[self.offset:self.offset + len(beliefs)]
        self.offset += len(beliefs)
        return answer


def test_candidate_examples_and_sample_accounting():
    _, ledger = example()
    v = ledger.view(0)
    settings = Settings(sample_batch=16)
    stream = np.zeros(600, dtype=int)
    stream[5] = 1
    pac = sampled_space(StreamModel(stream), v, 1, np.array([[0, 1], [1, 0]]), 0,
                        settings, np.random.default_rng(0), False)
    sprt = sampled_space(StreamModel(stream), v, 1, np.array([[0, 1], [1, 0]]), 0,
                         settings, np.random.default_rng(0), True)
    assert (pac.status, pac.used, pac.evaluated) == ("reject", 6, 16)
    assert (sprt.status, sprt.used, sprt.evaluated) == ("accept", 130, 144)
    assert sprt.score == pytest.approx(math.log(5) + 129 * math.log(.95 / .99))


def test_sequential_cap_is_inconclusive():
    _, ledger = example()
    d = sampled_space(StreamModel(np.zeros(20, dtype=int)), ledger.view(0), 1,
                      np.array([[0, 1], [1, 0]]), 0, Settings(sample_cap=10),
                      np.random.default_rng(0), True)
    assert d.status == "inconclusive"


@pytest.mark.parametrize("seed", range(5))
def test_exact_enforce_progress_and_agreement(seed):
    m, ledger = example(seed, 5)
    available = sum(len(h) for h in ledger.private)
    choices, stats = plan(m, ledger, "exact_selective", Settings(exact_batch=16), 1, 0)
    assert choices[0] == choices[1]
    assert stats["data_messages"] <= available
    assert stats["control_messages"] == 0


def test_baseline_message_accounting_and_seed_reproduction():
    a, trace_a = run_episode("always", seed=2, steps=12, model=GridModel(3, 3), trace=True)
    b, trace_b = run_episode("always", seed=2, steps=12, model=GridModel(3, 3), trace=True)
    assert a["delivered_messages"] == 24
    assert a["disagreements"] == 0
    assert a["final_entropy"] == b["final_entropy"]
    assert [r["next0"] for r in trace_a] == [r["next0"] for r in trace_b]
    never, _ = run_episode("never", seed=2, steps=12, model=GridModel(3, 3))
    assert never["delivered_messages"] == 0


def test_blackout_prevents_delivery():
    result, _ = run_episode("always", steps=4, blocked_steps=range(4))
    assert result["delivered_messages"] == result["records"] == 0
    assert result["attempted_messages"] == 8


@pytest.mark.parametrize("method", ["exact", "relaxed", "simp", "pac", "sprt"])
def test_no_missing_data_agrees_and_terminates(method):
    m, ledger = example()
    ledger.synchronize(m)
    results = [verify(m, ledger.view(r), method, seed=1) for r in range(2)]
    assert all(d.status == "accept" for d in results)
    assert results[0].candidate == results[1].candidate


@pytest.mark.parametrize("method", ["exact", "exact_early", "relaxed", "simp", "pac", "sprt", "hoeffding"])
def test_other_private_values_do_not_leak_into_local_verification(method):
    m, ledger = example(8, 3)
    before = verify(m, ledger.view(0), method, seed=77)
    ledger.private[1] = [Observation(o.time,o.robot,o.cell,1-o.value) for o in ledger.private[1]]
    after = verify(m, ledger.view(0), method, seed=77)
    assert (before.candidate,before.status,before.evaluations) == (after.candidate,after.status,after.evaluations)


def test_exact_early_matches_exhaustive_decision():
    for seed in range(15):
        m, ledger = example(seed,4)
        for r in range(2):
            a = verify(m,ledger.view(r),"exact")
            b = verify(m,ledger.view(r),"exact_early")
            assert a.status == b.status
            assert b.evaluations <= a.evaluations


def test_sequential_errors_by_exact_dynamic_programming():
    """Probability flow over all Bernoulli counts, with absorbing boundaries."""
    settings=Settings()
    boundary=math.log(2/settings.eta)
    for true_v in (.01,.05):
        active=np.array([1.])
        accepted=rejected=0.
        for n in range(1,settings.sample_cap+1):
            nxt=np.zeros(n+1)
            nxt[:-1]+=active*(1-true_v)
            nxt[1:]+=active*true_v
            k=np.arange(n+1)
            score=k*math.log(.05/.01)+(n-k)*math.log(.95/.99)
            yes,no=score<=-boundary,score>=boundary
            accepted+=nxt[yes].sum();rejected+=nxt[no].sum()
            nxt[yes|no]=0.;active=nxt
        assert accepted+rejected+active.sum() == pytest.approx(1.)
        if true_v==.05:
            assert accepted<=settings.eta/2
        else:
            assert rejected<=settings.eta/2
