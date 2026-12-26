import test from "node:test";
import assert from "node:assert/strict";
import {
  actions,
  choices,
  explanation,
  finalPrint,
  frame,
  layout,
  lotSize,
  prints,
  startingLots,
  traces,
} from "../src/lib/lot-replay.ts";

test("each ticket appears once, only in a recorded fill or the held position", () => {
  const covered = new Set<string>();
  for (const action of actions)
    for (const comparison of choices) {
      const rows = traces(action, comparison);
      for (const row of rows) {
        covered.add(row.path + row.action);
        let sold = 0;
        for (let tick = 0; tick <= finalPrint; tick++) {
          const state = frame(row, tick);
          sold += state.event.filled;
          assert.equal(state.event.ts, frame(rows[0], tick).event.ts);
          assert.equal(state.shares + sold, startingLots * lotSize);
          const tickets = layout(state.counts);
          assert.equal(tickets.length, startingLots);
          assert.equal(new Set(tickets.map((t) => t.column + "/" + t.level)).size, startingLots);
          assert.equal(tickets.filter((t) => !t.column).length * lotSize, state.shares);
          for (const [i, day] of row.days.entries()) {
            const actual = day.events
              .filter((_, j) => i * prints + j <= tick)
              .reduce((sum, e) => sum + e.filled, 0);
            assert.equal(state.counts[i + 1] * lotSize, actual);
          }
          if (state.atClose) assert.equal(state.shares, state.day.left);
          assert.equal(state.atClose, tick % prints === 2);
        }
      }
    }
  assert.equal(covered.size, 20);
});

test("distinguish timing, lot rounding, market blocks and a deliberate wait", () => {
  const [normal, thin, locked] = traces("sell", "locked");
  assert.deepEqual(frame(locked, finalPrint).counts, [4, 0, 0, 2, 2, 2]);
  assert.deepEqual(frame(normal, finalPrint).counts, [0, 10, 0, 0, 0, 0]);
  assert.deepEqual(frame(thin, finalPrint).counts, [0, 2, 2, 2, 2, 2]);
  assert.equal(explanation(frame(thin, 0)), "decision");
  assert.equal(explanation(frame(locked, 1)), "limit");
  assert.equal(explanation(frame(traces("sell", "halt")[2], 1)), "halted");
  assert.equal(explanation(frame(traces("sell", "half")[2], 1)), "rounded");
  assert.equal(explanation(frame(traces("wait", "locked")[2], 1)), "wait");
  assert.equal(explanation(frame(traces("hold", "locked")[2], 1)), "hold");
  assert.deepEqual(layout(frame(normal, 1).counts).slice(0, 5), layout(frame(normal, 0).counts).slice(0, 5));
});

test("a future print cannot change today's tickets, malformed histories stop the replay", () => {
  const r = structuredClone(traces("sell", "locked")[0]);
  const before = frame(r, 1);
  r.days[0].events[2].filled = 99;
  assert.deepEqual(frame(r, 1).counts, before.counts);
  assert.throws(() => frame(r, 2), /lot count/);
  r.days[0].events[2].filled = 400;
  assert.throws(() => frame(r, 2), /closing position/);
  assert.throws(() => frame(r, -1), RangeError);
  assert.throws(() => frame(r, finalPrint + 1), RangeError);
});
