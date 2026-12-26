import { useEffect, useMemo, useState } from "react";
import { editorial } from "../../lib/editorial";
import {
  actions,
  choices,
  explanation,
  finalPrint,
  frame,
  prints,
  traces,
  type Action,
  type Comparison,
} from "../../lib/lot-replay";
import TicketBoard from "./TicketBoard";
import "../../styles/lot-replay.css";

export default function LotReplay({ locale }: { locale: string }) {
  const words = editorial(locale);
  const t = (key: string) => words["fills." + key];
  const exit = (key: string) => words["exit." + key];
  const dayName = (i: number) => t("day").replace("{n}", String(i + 1));
  const money = new Intl.NumberFormat(locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const integer = new Intl.NumberFormat(locale);
  const clock = new Intl.DateTimeFormat(locale, {
    timeZone: "Asia/Shanghai",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
  const time = (ts: string) => clock.format(new Date(Number(BigInt(ts) / 1000000n)));
  const [action, setAction] = useState<Action>("sell");
  const [third, setThird] = useState<Comparison>("locked");
  const [active, setActive] = useState(2);
  const [tick, seek] = useState(finalPrint);
  const [playing, play] = useState(false);
  const [ready, setReady] = useState(false);
  const frames = useMemo(() => traces(action, third).map((r) => frame(r, tick)), [tick, action, third]);
  const state = frames[active];
  const { day, dayIndex, slot, event, shares } = state;
  const stamp = dayName(dayIndex) + " · " + time(event.ts);
  const reason = t("why." + explanation(state))
    .replace("{volume}", integer.format(event.volume))
    .replace("{filled}", integer.format(event.filled))
    .replace("{left}", integer.format(shares));
  // Compare the two closing accounts only for the scenario named in the text.
  const finding =
    tick === finalPrint && action === "sell" && third === "locked"
      ? t("finding")
          .replace("{value}", money.format((frames[2].day.nav - frames[0].day.nav) / 100))
          .replace("{cash}", money.format((frames[0].day.cash - frames[2].day.cash) / 100))
          .replace("{left}", integer.format(frames[2].day.left))
          .replace("{price}", money.format(frames[2].event.price / 100))
          .replace("{position}", money.format((frames[2].day.nav - frames[2].day.cash) / 100))
      : "";
  function jump(value: number) {
    play(false);
    seek(value);
  }
  function toggle() {
    if (!playing && tick === finalPrint) seek(0);
    play(!playing);
  }
  function selectCell(lane: number, column: number) {
    setActive(lane);
    jump(column ? column * prints - 1 : tick);
  }
  useEffect(() => {
    setReady(true);
    const stop = () => {
      if (document.hidden) play(false);
    };
    document.addEventListener("visibilitychange", stop);
    return () => document.removeEventListener("visibilitychange", stop);
  }, []);
  useEffect(() => {
    if (!playing) return;
    if (tick === finalPrint) {
      play(false);
      return;
    }
    const timer = window.setTimeout(() => seek((n) => Math.min(n + 1, finalPrint)), 1200);
    return () => window.clearTimeout(timer);
  }, [playing, tick]);

  return (
    <section className="lot-lab" data-ready={ready} data-tick={tick}>
      <div className="lot-choices">
        <label>
          {exit("action")}
          <select
            value={action}
            onChange={(e) => {
              play(false);
              setAction(e.target.value as Action);
            }}
          >
            {actions.map((k) => (
              <option key={k} value={k}>
                {exit(k)}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("third")}
          <select
            value={third}
            onChange={(e) => {
              play(false);
              setActive(2);
              setThird(e.target.value as Comparison);
            }}
          >
            {choices.map((k) => (
              <option key={k} value={k}>
                {exit(k)}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="lot-spread">
        <div className="lot-stage">
          <div className="lot-transport">
            <button type="button" data-play onClick={toggle}>
              <span aria-hidden="true">{playing ? "Ⅱ" : "▶"}</span>
              {playing ? exit("pause") : tick === finalPrint ? t("restart") : exit("play")}
            </button>
            <button
              type="button"
              aria-label={t("back")}
              title={t("back")}
              disabled={!tick}
              onClick={() => jump(tick - 1)}
            >
              ‹
            </button>
            <input
              aria-label={t("scrub")}
              aria-valuetext={stamp}
              type="range"
              min={0}
              max={finalPrint}
              value={tick}
              onChange={(e) => jump(Number(e.target.value))}
            />
            <button
              type="button"
              aria-label={t("forward")}
              title={t("forward")}
              disabled={tick === finalPrint}
              onClick={() => jump(tick + 1)}
            >
              ›
            </button>
            <output>{stamp}</output>
          </div>
          <TicketBoard frames={frames} active={active} t={t} pause={() => play(false)} select={selectCell} />
          <div className="lot-days" role="group" aria-label={t("close")}>
            {state.run.days.map((_, i) => (
              <button
                type="button"
                key={i}
                aria-pressed={dayIndex === i}
                aria-label={dayName(i) + " · " + t("last")}
                onClick={() => jump((i + 1) * prints - 1)}
              >
                {dayName(i)}
              </button>
            ))}
          </div>
        </div>
        <aside className="lot-audit" aria-label={t("inspect")}>
          <h2>{t("inspect")}</h2>
          <div className="lane-choices" role="group" aria-label={t("pick")}>
            {frames.map(({ run, shares }, i) => (
              <button
                key={i}
                type="button"
                disabled={!ready}
                className={"row-" + i}
                data-market={run.path}
                aria-pressed={active === i}
                onClick={() => {
                  play(false);
                  setActive(i);
                }}
              >
                <span className="account-key">{["I", "II", "III"][i]}</span>
                <span>{exit(run.path)}</span>
                <strong>{integer.format(shares)}</strong>
              </button>
            ))}
          </div>
          <div className="lot-receipt" data-account={state.run.path}>
            <p>
              {stamp} <span>{t("zone")}</span>
            </p>
            <div role="group" aria-label={t("slot")} className="lot-times">
              {day.events.map((point, i) => (
                <button
                  type="button"
                  key={point.ts}
                  aria-pressed={slot === i}
                  onClick={() => jump(dayIndex * prints + i)}
                >
                  {time(point.ts)}
                </button>
              ))}
            </div>
            <dl>
              <div>
                <dt>{exit("order")}</dt>
                <dd>{integer.format(day.order)}</dd>
              </div>
              <div>
                <dt>{exit("volume")}</dt>
                <dd>{integer.format(event.volume)}</dd>
              </div>
              <div>
                <dt>{exit("fill")}</dt>
                <dd data-fill>{integer.format(event.filled)}</dd>
              </div>
              <div>
                <dt>{t("left")}</dt>
                <dd data-held>{integer.format(shares)}</dd>
              </div>
            </dl>
            <p className="lot-explanation" aria-live={playing ? "off" : "polite"}>
              {reason}
            </p>
          </div>
        </aside>
      </div>
      <section className="lot-totals" aria-labelledby="totals-title">
        <h2 id="totals-title">
          {dayName(dayIndex)} · {t("balances")}
        </h2>
        {finding && <p className="lot-finding">{finding}</p>}
        {state.atClose ? (
          <table>
            <thead>
              <tr>
                <th scope="col">{exit("market")}</th>
                <th scope="col">{t("left")}</th>
                <th scope="col">{exit("cash")}</th>
                <th scope="col">{exit("value")}</th>
              </tr>
            </thead>
            <tbody>
              {frames.map(({ run, day }, i) => (
                <tr key={i} aria-current={active === i ? "true" : undefined}>
                  <th scope="row">{exit(run.path)}</th>
                  <td>{integer.format(day.left)}</td>
                  <td>{money.format(day.cash / 100)}</td>
                  <td>{money.format(day.nav / 100)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <div>
            <p>{t("unposted")}</p>
            <button type="button" onClick={() => jump((dayIndex + 1) * prints - 1)}>
              {t("jumpClose")} →
            </button>
          </div>
        )}
      </section>
      <details className="lot-rules">
        <summary>{t("assumptions")}</summary>
        <p>{t("timing")}</p>
        <p>{exit("scope")}</p>
        <p>{t("limits")}</p>
      </details>
    </section>
  );
}
