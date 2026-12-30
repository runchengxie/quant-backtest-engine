"""Ensure bounded frame encoding preserves minute-session.v3 input bytes."""

import json

import pandas as pd
import pytest

from quant_backtest_core.backtest import _minute_checkpoint as checkpoint


def legacy(frame):
    return checkpoint._wire(
        {
            "columns": frame.columns.tolist(),
            "index": frame.index.tolist(),
            "dtypes": [str(dtype) for dtype in frame.dtypes],
            "data": frame.to_dict("list"),
        }
    )


def test_frame_conversion_is_bounded_before_encoding(monkeypatch):
    data = pd.DataFrame({"symbol": ["Test"] * 25000, "price": range(25000)})
    expected = checkpoint._digest(legacy(data))
    original = pd.DataFrame.to_dict
    calls = []

    def watch(frame, *args, **kwargs):
        if args and args[0] == "list":
            calls.append(len(frame))
            assert len(frame) <= 8192
        return original(frame, *args, **kwargs)

    monkeypatch.setattr(pd.DataFrame, "to_dict", watch)
    frame = checkpoint._frame_binding(data)
    assert checkpoint._binding_digest(frame) == expected
    assert calls and sum(calls) == 50000


@pytest.mark.parametrize("n", [0, 1, 2, 3, 6, 7])
def test_binding_bytes_match_original_encoding(n, monkeypatch):
    times = pd.date_range("2025-11-02 00:30", periods=7, freq="30min", tz="America/New_York")
    frame = pd.DataFrame(
        {
            "a\n": times,
            "b": [0.0, -0.0, 1.0000000000000002, 1e-13, float("nan"), float("-inf"), float("inf")],
            "s": ["样本", 'a"b', "\\", "🙂", None, "x", "x"],
            "v": pd.array([True, False, None, False, True, False, True], dtype="boolean"),
            "k": pd.array([1, 2, None, 3, 4, 5, 6], dtype="Int64"),
        }
    )
    frame.index = pd.MultiIndex.from_arrays((times, range(7)))
    data = frame.iloc[:n]
    monkeypatch.setattr(checkpoint, "_BINDING_ROWS", 3)
    actual = {"z": checkpoint._frame_binding(data), "a": [1, {"x": 2}]}
    expected = {"z": legacy(data), "a": [1, {"x": 2}]}
    assert (
        b"".join(checkpoint._binding_bytes(actual))
        == json.dumps(expected, sort_keys=True, allow_nan=False).encode()
    )
    assert checkpoint._binding_digest(actual) == checkpoint._digest(expected)


def test_binding_covers_tail_values_labels_and_order(monkeypatch):
    monkeypatch.setattr(checkpoint, "_BINDING_ROWS", 2)
    data = pd.DataFrame({"x": [1, 2, 3], "y": [2, 3, 4]})

    def binding(frame):
        return checkpoint._binding_digest(checkpoint._frame_binding(frame))

    changed = data.copy()
    changed.loc[2, "x"] += 1
    cases = [
        data,
        changed,
        data[["y", "x"]],
        data.iloc[::-1],
        data.astype(float),
        data.set_axis([0, 1, 3]),
    ]
    assert len(set(map(binding, cases))) == len(cases)


@pytest.mark.parametrize("locked,valuation", [(True, False), (False, True)])
def test_whole_session_matches_eager_binding_with_same_source(monkeypatch, locked, valuation):
    from test_minute_session_actions import make

    monkeypatch.setattr(checkpoint, "_BINDING_ROWS", 2)
    actual = make(600, locked, valuation).binding
    monkeypatch.setattr(checkpoint, "_frame_binding", legacy)
    monkeypatch.setattr(checkpoint, "_binding_digest", checkpoint._digest)
    assert actual == make(600, locked, valuation).binding


@pytest.mark.parametrize("zone", [None, "America/New_York", "Asia/Shanghai"])
def test_repeated_datetimes_keep_each_wire_value_across_chunks(zone, monkeypatch):
    times = pd.date_range("2025-11-02 00:45", periods=5, freq="30min", tz=zone)
    times = times.as_unit("ns") + pd.Timedelta(nanoseconds=1)
    times = times.insert(3, pd.NaT).repeat([12, 5, 11, 16, 7, 3])
    frame = pd.DataFrame({"time": times, "x": range(len(times))})
    expected = checkpoint._digest(legacy(frame))
    monkeypatch.setattr(checkpoint, "_BINDING_ROWS", 12)
    calls = []
    original = checkpoint._wire

    def counted(value):
        if isinstance(value, pd.Timestamp):
            calls.append(value)
        return original(value)

    monkeypatch.setattr(checkpoint, "_wire", counted)
    assert checkpoint._binding_digest(checkpoint._frame_binding(frame)) == expected
    assert len(calls) < len(frame) // 2


def test_mixed_objects_cannot_take_the_plain_number_path():
    # JSON accepts tuples as lists, but the financial wire format distinguishes them.
    times = [pd.Timestamp("2026-03-19T09:30:00+00:00")]
    times.append(times[0].tz_convert("America/New_York"))
    values = [(1, 2), [1, 2], {"x": 1}, None, *times, float("inf"), True]
    frame = pd.DataFrame({"object": pd.Series(values, dtype=object)})
    assert checkpoint._binding_digest(checkpoint._frame_binding(frame)) == checkpoint._digest(
        legacy(frame)
    )
