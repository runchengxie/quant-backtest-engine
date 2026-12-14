import { useState } from "react";
import type { Event, LearningTrace } from "../../lib/trace-schema";
import { diagramText } from "../../lib/diagram-catalog";
import {
  alignedPathRecord,
  recordClock,
  recordMoneyUnit,
} from "../../lib/diagram-records";
import { compareSnapshots, recordedPathGeometry } from "../../lib/path-geometry";
import { RecordNumber, RecordValues } from "./RecordPrimitives";

type Props = {
  trace: LearningTrace;
  traces: LearningTrace[];
  event: Event;
  locale: string;
  ready: boolean;
  label: (key: string) => string;
  selectPath: (presetId: string, eventId: string) => void;
};
export default function PathsDiagram({
  trace,
  traces,
  event,
  locale,
  ready,
  label,
  selectPath,
}: Props) {
  const t = (key: Parameters<typeof diagramText>[1]) =>
    diagramText(locale, key);
  const [expanded, setExpanded] = useState(false);
  const base = traces.find(p => p.preset_id === "thin");
  const [comparisonId, setComparisonId] = useState("deep");
  const other = trace === base ? traces.find(p => p.preset_id === comparisonId) : trace;
  const pair = base && other ? compareSnapshots(base, other) : null;
  const firstMatch = pair?.first?.match;
  const current = pair?.rows.find(row =>
    (trace === base ? row.event : row.match)?.event_id === event.event_id);
  const split = base?.events[1];
  const last = base?.events.at(-1);
  const choices = (["thin", "market-up", "feedback"] as const).flatMap(id => {
    const path = traces.find(p => p.preset_id === id);
    if (!base || !split || !last || !path || !base.units.quantity ||
        path.units.quantity !== base.units.quantity) return [];
    const start = alignedPathRecord(base, split, path);
    const end = alignedPathRecord(base, last, path);
    if (!start || !end || start.values.quantity !== split.values.quantity ||
        start.values.cash !== split.values.cash || start.values.quantity == null ||
        start.values.cash == null) return [];
    return [{ id, end }];
  });
  const geometry = recordedPathGeometry(trace, traces);
  const point = trace.comparison?.points.find((p) => p.id === event.event_id);
  const first = trace.events[0];
  const common = traces.every(
    (path) =>
      path.currency === trace.currency &&
      path.units.money === trace.units.money &&
      ["cash", "quantity", "next_target"].every(
        (k) => path.events[0].values[k] === first.values[k],
      ) &&
      path.events[0].clock.value === first.clock.value,
  );
  return (
    <div className="path-diagram" data-trajectory={geometry !== null}>
      {common && (
        <div className="path-origin">
          <span className="path-origin-dot" aria-hidden="true" />
          <span>{t("paths.origin")}</span>
          <span>
            {t("paths.cash")}{" "}
            <RecordNumber value={first.values.cash} locale={locale} />{" "}
            {recordMoneyUnit(trace, locale)}
          </span>
          <span>
            {t("paths.quantity")}{" "}
            <RecordNumber value={first.values.quantity} locale={locale} />
          </span>
        </div>
      )}
      {pair && other && base && (
        <div className="path-pair">
          <strong>{label("scenario." + other.preset_id)} − {label("scenario." + base.preset_id)}</strong>
          <div className="pair-values">
            <time>{recordClock(event, locale, true)}</time>
            <span>{t("paths.quantity")} <b>{current?.quantity ?? t("unknown")}</b></span>
            <span>{t("paths.cash")} <b>{current?.cash ?? t("unknown")}</b> {recordMoneyUnit(trace, locale)}</span>
          </div>
          <div className="pair-actions">
            {firstMatch && <button type="button" disabled={!ready}
              onClick={() => selectPath(other.preset_id, firstMatch.event_id)}>
              {t("paths.first")} · {recordClock(firstMatch, locale, true)}
            </button>}
            <button type="button" disabled={!ready} aria-expanded={expanded}
              onClick={() => setExpanded(!expanded)}>
              {t(expanded ? "paths.pair" : "paths.all")}
            </button>
          </div>
        </div>
      )}
      <p className="motion-note">{t("paths.note")}</p>
      {geometry && <p className="path-scale">{diagramText(locale, "paths.scale", {maximum: new Intl.NumberFormat(locale).format(geometry.maximum)})}</p>}
      <div className="path-axis" aria-hidden="true">
        <span>{t("paths.conditions")}</span>
        <div>
          {trace.events.map((e, i) => (
            <span key={e.event_id} style={geometry ? {left: `${geometry.x[i]}%`} : undefined}>
              {recordClock(e, locale, true)}
              <small>{label("phase." + e.stage)}</small>
            </span>
          ))}
        </div>
        <span>{t("paths.clock")}</span>
      </div>
      <div className="teaching-paths motion-paths" data-common-start={common}>
        {traces.map((path) => {
          const coordinates = geometry?.paths.get(path.preset_id);
          const active = path.preset_id === trace.preset_id;
          const record = alignedPathRecord(trace, event, path);
          const reached = record
            ? path.events.findIndex((e) => e.event_id === record.event_id)
            : -1;
          return (
            <article
              className="path-lane"
              hidden={!!pair && !expanded && path !== base && path !== other}
              key={path.preset_id}
              data-preset={path.preset_id}
              data-active={active}
              data-aligned-record={record?.event_id ?? ""}
            >
              <h4>{label("scenario." + path.preset_id)}</h4>
              <div className="path-plot" data-trajectory={!!coordinates}>
                {coordinates && <svg className="path-trajectory" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true" focusable="false">
                  <line x1="12" x2="88" y1="80" y2="80" className="path-zero" vectorEffect="non-scaling-stroke" />
                  {reached >= 0 && <line x1={coordinates[reached].x} x2={coordinates[reached].x}
                    y1="0" y2="100" className="path-cursor" vectorEffect="non-scaling-stroke" />}
                </svg>}
              <ol className="path-events">
                {path.events.map((e, i) => {
                  const aligned =
                    point?.events[path.preset_id] === e.event_id &&
                    record !== null;
                  return (
                    <li
                      key={e.event_id}
                      data-event={e.event_id}
                      data-active={active && e.event_id === event.event_id}
                      data-reached={i <= reached}
                      data-aligned={aligned}
                    >
                      <button
                        type="button"
                        style={coordinates ? {left:`${coordinates[i].x}%`,top:`${coordinates[i].y}%`} : undefined}
                        disabled={!ready}
                        aria-pressed={active && e.event_id === event.event_id}
                        onClick={() => {
                          if (path === base && other) setComparisonId(other.preset_id);
                          selectPath(path.preset_id, e.event_id);
                        }}
                        aria-label={
                          diagramText(locale, "paths.inspect", {
                            name: label("scenario." + path.preset_id),
                          }) +
                          " · " +
                          recordClock(e, locale) +
                          " · " +
                          label("phase." + e.stage) +
                          (coordinates ? " · " + t("paths.quantity") + " " + String(e.values.quantity) : "")
                        }
                      >
                        <span className="motion-path-point" aria-hidden="true">
                          {i + 1}
                        </span>
                        {coordinates && <span className="path-record-quantity"><RecordNumber value={e.values.quantity} locale={locale}/></span>}
                        <span className="path-event-label">
                          {recordClock(e, locale, true)}
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ol>
              </div>
              <RecordValues
                keys={["quantity", "cash", "next_target"]}
                event={record}
                locale={locale}
                className="path-summary"
              />
              {!record && <p className="path-no-match">{t("paths.noMatch")}</p>}
            </article>
          );
        })}
      </div>
      {split && base && choices.length === 3 && (
        <section className="path-branches">
          <h4>{t("paths.branch")}</h4>
          <p>{t("paths.branchNote")}</p>
          <button type="button" disabled={!ready} className="branch-start"
            onClick={() => selectPath(base.preset_id, split.event_id)}>
            {recordClock(split, locale, true)} · {t("paths.quantity")}{" "}
            <RecordNumber value={split.values.quantity} locale={locale} /> · {t("paths.cash")}{" "}
            <RecordNumber value={split.values.cash} locale={locale} /> {recordMoneyUnit(base, locale)}
          </button>
          <div className="branch-choices">
            {choices.map(({id,end}) => (
              <button type="button" key={id} disabled={!ready} data-branch={id}
                aria-pressed={trace.preset_id === id && event.event_id === end.event_id}
                onClick={() => {
                  if (id === "thin") setComparisonId("market-up");
                  selectPath(id, end.event_id);
                }}>
                <strong>{t(`paths.${id}`)}</strong>
                <span>{recordClock(end, locale, true)}</span>
                <span>{t("paths.quantity")} <RecordNumber value={end.values.quantity} locale={locale} /></span>
                <span>{t("paths.cash")} <RecordNumber value={end.values.cash} locale={locale} /> {recordMoneyUnit(base, locale)}</span>
              </button>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
