import recorded from "../data/exit-lab.json" with { type: "json" };

export const choices = ["locked", "half", "halt"] as const;
export const actions = ["sell", "reduce", "wait", "hold"] as const;
export type Comparison = (typeof choices)[number];
export type Action = (typeof actions)[number];
export type Run = (typeof recorded.rows)[number];
export const tradingDays = 5;
export const prints = 3;
export const finalPrint = tradingDays * prints - 1;
export const lotSize = 100;
export const startingLots = 10;

export function traces(action: Action, comparison: Comparison): Run[] {
  return ["normal", "thin", comparison].map((path) => {
    const matches = recorded.rows.filter((r) => r.path === path && r.action === action);
    if (matches.length !== 1 || matches[0].days.length !== tradingDays) {
      throw Error("Expected one five-day trace per account");
    }
    return matches[0];
  });
}

// Column 0 is the unfilled position. Columns 1–5 contain recorded fills
// on the corresponding trading day, never the desired order quantities.
// Cash and account value are only recorded at the close. Do not interpolate.
export function frame(run: Run, tick: number) {
  if (!Number.isInteger(tick) || tick < 0 || tick > finalPrint) {
    throw RangeError("Invalid replay position");
  }
  const dayIndex = Math.floor(tick / prints);
  const slot = tick % prints;
  const days = run.days;
  let left = startingLots;
  const columns = days.map((day, i) => {
    if (day.events.length !== prints) throw Error("Expected three observations per day");
    if (i > dayIndex) return 0;
    const stop = i === dayIndex ? slot : prints - 1;
    let sold = 0;
    for (const event of day.events.slice(0, stop + 1)) {
      const count = event.filled / lotSize;
      if (!Number.isInteger(count) || count < 0 || count > left) throw Error("Invalid lot count");
      sold += count;
      left -= count;
    }
    if (stop === prints - 1 && left * lotSize !== day.left) {
      throw Error("Recorded fills do not match the closing position");
    }
    return sold;
  });
  const day = days[dayIndex];
  const event = day.events[slot];
  return {
    run,
    dayIndex,
    slot,
    day,
    event,
    counts: [left, ...columns],
    shares: left * lotSize,
    atClose: slot === prints - 1,
  };
}

export type Frame = ReturnType<typeof frame>;

export function explanation({ run, day, dayIndex, slot, event, shares }: Frame) {
  if (run.action === "hold") return "hold";
  if (run.action === "wait" && dayIndex === 0) return "wait";
  if (!day.order) return "empty";
  if (event.state !== "open") return event.state;
  if (!slot) return "decision";
  if (!event.filled) return "complete";
  if (!shares) return "cleared";
  if (event.volume === 2500) return "rounded";
  return "filled";
}

// IDs remain stable across the whole replay. They describe the drawing
// order only. No tax lots or queue identities are available in the fixture.
export function layout(counts: number[]) {
  const tickets: { column: number; level: number }[] = [];
  for (let level = 0; level < counts[0]; level++) tickets.push({ column: 0, level });
  for (let col = counts.length - 1; col > 0; col--) {
    for (let level = counts[col] - 1; level >= 0; level--) tickets.push({ column: col, level });
  }
  return tickets;
}
