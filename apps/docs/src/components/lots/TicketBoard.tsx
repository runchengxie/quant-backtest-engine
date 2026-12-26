import { useEffect, useRef, useState, type PointerEvent } from "react";
import { type Frame, layout } from "../../lib/lot-replay";
import { height, initialView, orbit, planView, projection, width, x, z, type View } from "./project";

type Props = {
  frames: Frame[];
  active: number;
  t: (key: string) => string;
  select: (lane: number, column: number) => void;
  pause: () => void;
};
const names = ["I", "II", "III"];
const mix = (from: number, to: number, f: number) => from + (to - from) * f;
const coordinates = (frames: Frame[]) =>
  frames.map((row) =>
    layout(row.counts).map((tile) => ({ x: x(tile.column), y: 0.055 + tile.level * 0.112, turn: 0 })),
  );
type Positions = ReturnType<typeof coordinates>;

// Interruption starts the next motion from the visible location, even if a
// reader reverses direction on the scrubber halfway through a transfer.
function useTickets(frames: Frame[]) {
  const [positions, setPositions] = useState<Positions>(() => coordinates(frames));
  const current = useRef(positions);
  useEffect(() => {
    const from = current.current,
      to = coordinates(frames);
    function apply(next: Positions) {
      current.current = next;
      setPositions(next);
    }
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (
      reduced.matches ||
      to.every((row, i) => row.every((v, j) => v.x === from[i][j].x && v.y === from[i][j].y))
    ) {
      apply(to);
      return;
    }
    const start = performance.now();
    let id: number;
    const advance = (now: number) => {
      const t = Math.min(1, (now - start) / 560);
      if (t >= 1 || reduced.matches) {
        apply(to);
        return;
      }
      apply(
        to.map((row, i) =>
          row.map((dest, j) => {
            const origin = from[i][j];
            if (dest.x === origin.x && dest.y === origin.y) return dest;
            const order = dest.x > origin.x ? 9 - j : j;
            const a = Math.min(1, Math.max(0, (t - 0.022 * order) / 0.8));
            const smooth = a * a * (3 - 2 * a);
            const lift = 4 * a * (1 - a);
            return {
              x: mix(origin.x, dest.x, smooth),
              y: mix(origin.y, dest.y, smooth) + 0.95 * lift,
              turn: mix(origin.turn, 0, smooth) + 0.13 * lift,
            };
          }),
        ),
      );
      id = requestAnimationFrame(advance);
    };
    id = requestAnimationFrame(advance);
    return () => cancelAnimationFrame(id);
  }, [frames]);
  return positions;
}

export default function TicketBoard({ frames, active, t, select, pause }: Props) {
  const [view, setView] = useState<View>(initialView);
  const cameraMotion = useRef<number | null>(null);
  function stopCamera() {
    if (cameraMotion.current !== null) cancelAnimationFrame(cameraMotion.current);
    cameraMotion.current = null;
  }
  useEffect(() => stopCamera, []);
  function turnTo(target: View) {
    stopCamera();
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (reduced.matches) {
      setView(target);
      return;
    }
    const start = performance.now();
    const interpolate = (now: number) => {
      const a = Math.min(1, Math.max(0, (now - start) / 320));
      if (a === 1 || reduced.matches) {
        setView(target);
        cameraMotion.current = null;
        return;
      }
      const eased = a * a * (3 - 2 * a);
      setView({
        yaw: mix(view.yaw, target.yaw, eased),
        elevation: mix(view.elevation, target.elevation, eased),
      });
      cameraMotion.current = requestAnimationFrame(interpolate);
    };
    cameraMotion.current = requestAnimationFrame(interpolate);
  }
  const [hover, setHover] = useState("");
  const [moving, setMoving] = useState(false);
  const drag = useRef<{ id: number; x: number; y: number; start: View; cell: string; moved: boolean } | null>(
    null,
  );
  const tickets = useTickets(frames);
  const { point, plane } = projection(view);
  const column = frames[0].dayIndex + 1;
  const plan = view.elevation > 85;
  const startDrag = (e: PointerEvent<SVGSVGElement>) => {
    if (!e.isPrimary || e.button !== 0) return;
    stopCamera();
    const cell = (e.target as Element).closest("[data-cell]")?.getAttribute("data-cell") || "";
    drag.current = { id: e.pointerId, x: e.clientX, y: e.clientY, start: view, cell, moved: false };
    e.currentTarget.setPointerCapture(e.pointerId);
  };
  const turn = (e: PointerEvent<SVGSVGElement>) => {
    const g = drag.current;
    if (!g || g.id !== e.pointerId) return;
    const dx = e.clientX - g.x,
      dy = e.clientY - g.y;
    if (!g.moved && Math.hypot(dx, dy) < 4) return;
    if (!g.moved) {
      g.moved = true;
      setMoving(true);
      setHover("");
      pause();
    }
    const factor = 95 / e.currentTarget.getBoundingClientRect().width;
    setView(orbit(g.start, dx * factor, dy * factor));
  };
  const release = (e: PointerEvent<SVGSVGElement>) => {
    const g = drag.current;
    if (!g || g.id !== e.pointerId) return;
    if (!g.moved && g.cell && e.type === "pointerup") {
      const [row, col] = g.cell.split(":").map(Number);
      select(row, col);
    }
    drag.current = null;
    setMoving(false);
    setHover("");
  };

  return (
    <figure className="ticket-board">
      <div className="board-tools">
        <span>{t("unit")}</span>
        <div>
          <button
            type="button"
            aria-label={t("turnLeft")}
            title={t("turnLeft")}
            onClick={() => turnTo(orbit(view, 12, 0))}
            disabled={view.yaw <= -32}
          >
            ↶
          </button>
          <button
            type="button"
            aria-label={t("turnRight")}
            title={t("turnRight")}
            onClick={() => turnTo(orbit(view, -12, 0))}
            disabled={view.yaw >= 32}
          >
            ↷
          </button>
          <button type="button" onClick={() => turnTo(plan ? initialView : planView)}>
            {plan ? t("angle") : t("top")}
          </button>
          <button type="button" onClick={() => turnTo(initialView)}>
            {t("resetView")}
          </button>
        </div>
      </div>
      <svg
        className="lot-plate"
        viewBox={"0 0 " + width + " " + height}
        aria-hidden="true"
        data-turning={moving}
        data-yaw={view.yaw.toFixed(1)}
        data-elevation={view.elevation.toFixed(1)}
        onPointerDown={startDrag}
        onPointerMove={turn}
        onPointerUp={release}
        onPointerCancel={release}
        onLostPointerCapture={release}
      >
        <defs>
          <pattern id="strike" width="7" height="7" patternUnits="userSpaceOnUse">
            <path d="M-1 1L1 -1M0 7L7 0M6 8L8 6" stroke="var(--brick)" opacity=".35" strokeWidth="1" />
          </pattern>
          <g id="slip">
            <rect
              x="-50"
              y="-32"
              width="100"
              height="64"
              rx="1.6"
              fill="var(--ticket)"
              stroke="currentColor"
              strokeWidth="1.85"
            />
            <path
              d="M-47 -29H47V29H-47Z M-37 -29V29 M37 -29V29"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.05"
            />
            <path
              d="M-44 -22V10M-41 -22V10 M41 -10V22 M44 -10V22 M-33 -24H-8 M8 -24H33 M-33 24H-8 M8 24H33"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.05"
            />
            <path
              d="M-31 -7H-18M-31 -2H-21M-31 3H-18M-31 8H-21M18 -8H31M21 -3H31M18 2H31M21 7H31"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.05"
            />
            <circle r="18" fill="currentColor" />
            <circle r="21" fill="none" stroke="currentColor" strokeWidth=".75" />
          </g>
        </defs>
        {frames[0].counts.map((_, col) => (
          <text
            key={col}
            {...point(x(col), 1.07, -3.88)}
            className={col === column ? "selected-label" : "column-label"}
          >
            {col ? t("day").replace("{n}", String(col)) : t("held")}
          </text>
        ))}
        {frames.map(({ run, counts }, lane) => {
          const rowZ = z(lane),
            selected = active === lane;
          const destination = layout(counts);
          return (
            <g key={lane} className={"account row-" + lane} data-active={selected} data-lane={lane}>
              <g transform={plane(-0.05, 0, rowZ, 0, 13.86)}>
                <rect x="-50" y="-7.6" width="100" height="15.2" className="paper-track" />
                <path d="M-50 -7.6H50M-50 7.6H50M-28.15 -7.6V7.6" className="track-line" />
              </g>
              <text {...point(-6.62, 0, rowZ)} className="row-roman">
                {names[lane]}
              </text>
              {counts.map((count, col) => {
                const cell = lane + ":" + col;
                const blocked = col > 0 && col <= column && run.days[col - 1].events[0].state !== "open";
                return (
                  <g
                    key={cell}
                    data-cell={cell}
                    data-lots={count}
                    data-available={col <= column}
                    onPointerEnter={() => !moving && setHover(cell)}
                    onPointerLeave={() => setHover("")}
                  >
                    <g transform={plane(x(col), 0.01, rowZ)}>
                      <rect x="-55" y="-49" width="110" height="98" fill="transparent" />
                      <rect
                        className="pocket"
                        x="-50"
                        y="-32"
                        width="100"
                        height="64"
                        fill={blocked ? "url(#strike)" : "none"}
                        data-selected={(selected && col === column) || hover === cell}
                      />
                      {blocked && <path d="M-10 -10L10 10M-10 10L10 -10" className="blocked" />}
                      {col <= column && !count && !blocked && <path d="M-7 0H7" className="empty" />}
                    </g>
                  </g>
                );
              })}
              <g className="ticket-run">
                {tickets[lane]
                  .map((ticket, j) => ({ ...ticket, j }))
                  .sort((a, b) => a.y - b.y)
                  .map((tile) => (
                    <g key={tile.j} data-ticket={tile.j}>
                      <use href="#slip" transform={plane(tile.x, tile.y, rowZ, tile.turn)} />
                    </g>
                  ))}
              </g>
              {counts.map((count, col) => {
                if (!count) return null;
                // Keep the seal on its top ticket, including during a reversal.
                const top = destination.findIndex((item) => item.column === col && item.level === count - 1);
                const tile = tickets[lane][top];
                const center = point(tile.x, tile.y, rowZ);
                return (
                  <g
                    key={col}
                    data-cell={lane + ":" + col}
                    onPointerEnter={() => !moving && setHover(lane + ":" + col)}
                    onPointerLeave={() => setHover("")}
                  >
                    <g transform={plane(tile.x, tile.y, rowZ, tile.turn)}>
                      <rect x="-50" y="-32" width="100" height="64" fill="transparent" />
                    </g>
                    <circle cx={center.x} cy={center.y} r="13" className="stack-seal" />
                    <text {...center} className="stack-number">
                      {count}
                    </text>
                  </g>
                );
              })}
            </g>
          );
        })}
      </svg>
      <figcaption>{t("gesture")}</figcaption>
    </figure>
  );
}
