"""Random draws are keyed by semantic events, never execution order."""

import math

import pytest


def stream(seed=7, namespace=("market", "path-a")):
    from quant_backtest_core.scenarios.random_streams import RandomStream

    return RandomStream(seed, namespace)


def test_keyed_uniform_and_normal_are_reproducible_and_do_not_share_a_cursor():
    a = stream()
    expected = [(a.uniform("A", t), a.normal("A", t)) for t in range(10)]
    for t in reversed(range(100)):
        a.uniform("unrelated", t)
        a.normal("unrelated", t)
    assert [(a.uniform("A", t), a.normal("A", t)) for t in range(10)] == expected
    assert [(stream().uniform("A", t), stream().normal("A", t)) for t in range(10)] == expected
    assert all(0 < uniform < 1 and math.isfinite(normal) for uniform, normal in expected)
    assert a.uniform("A", 1) != a.uniform("A", "1")
    assert a.stream_id != stream(namespace=("execution", "path-a")).stream_id
    assert a.derived_seed != stream(seed=8).derived_seed


@pytest.mark.parametrize(
    "seed, namespace", [(True, ("market",)), (1.0, ("market",)), (1, ()), (1, ("",)), (1, (3,))]
)
def test_stream_rejects_ambiguous_seed_and_namespace(seed, namespace):
    with pytest.raises((TypeError, ValueError)):
        stream(seed, namespace)


def test_event_keys_require_explicit_stable_types():
    a = stream()
    for key in (True, 1.5, None, [1], {"event": 1}):
        with pytest.raises((TypeError, ValueError)):
            a.uniform(key)
