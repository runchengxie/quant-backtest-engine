<h2 id="product-question">Question</h2>

You have CNY 14. A costs 6 per share and B costs 4. Can you afford one share of A and two of B?

<h2 id="product-try">Try it</h2>

Compare No minimum fee with Minimum fee 1. In each case step from Heuristic to Bounded optimum. The full grid uses a different fixed target. Each square shows a pair of share counts and its color indicates whether it fits the budget.

<h2 id="product-read">Read the result</h2>

Without a minimum fee, those three shares use exactly CNY 14. A minimum of CNY 1 on each of the two trades brings that purchase to CNY 16. The selected alternative buys one share of each for CNY 10, pays CNY 2 in fees and leaves CNY 2.

Inspect the selected square and its neighbors for cash and feasibility. A midpoint between whole-share portfolios may require half a share, outside the allowed choices. This discrete restriction gives a nonconvex feasible set. There are no continuous trading choices between grid points. Read failed feasibility checks as rejected choices.

<h2 id="product-unknown">Evidence limits</h2>

The search covers only {0,1,2,3}², or 16 choices. Optimality applies within that domain. No continuous descent is recorded, and the case supplies neither general global-optimality proof nor an HJB solution.
