"""Synthetic identification check only. No venue parameters are estimated."""

from quant_backtest_core.backtest.impact import LinearImpact
from quant_backtest_core.microstructure.matching import MatchingEngine


def filled(ahead, sale):
    book = MatchingEngine()
    if ahead:
        book.apply_order("ahead", 1, 100, ahead)
    book.apply_order("own", 1, 100, 5)
    trade = book.apply_order("sale", -1, 100, sale)
    return sum(fill.volume for fill in trade.fills if fill.buy_id == "own")


def offset(coefficient, quantity):
    return LinearImpact(permanent=coefficient).execute("A", 0, quantity)


def evaluate(predict, candidates, train, holdout):
    def mae(parameter, sample):
        return sum(abs(predict(parameter, x) - y) for x, y in sample) / len(sample)

    errors = {key: mae(key, train) for key in candidates}
    best = [key for key, value in errors.items() if value == min(errors.values())]
    if len(best) != 1:
        raise ValueError("ambiguous fit")
    return best[0], mae(best[0], holdout)


if __name__ == "__main__":
    queue = evaluate(filled, range(11), [(3, 0), (7, 2), (9, 4)], [(6, 1), (12, 5)])
    impact = evaluate(
        offset, [0, 0.0001, 0.0002], [(100, 0.005), (200, 0.01)], [(400, 0.02)]
    )
    if queue != (5, 0) or impact != (0.0001, 0):
        raise ValueError("synthetic holdout mismatch")
    print("synthetic only: (parameter, holdout MAE)", queue, impact)
