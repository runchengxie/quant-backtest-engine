import { useEffect, useState } from "react";
import data from "../data/exit-lab.json";
import { editorial } from "../lib/editorial";
import { route } from "../lib/routes";
import "../styles/decision.css";

const paths = [...new Set(data.rows.map(r => r.path))];
type Run = typeof data.rows[number];
const last = (r:Run) => r.days[r.days.length-1];
const signature = (r:Run) => JSON.stringify(r.days.map(d => [d.left,d.nav]));

export default function ExitLab({locale}:{locale:string}) {
  const labels = editorial(locale);
  const t = (key:string) => labels["exit."+key];
  const money = (v:number) => (v/100).toLocaleString(locale,{minimumFractionDigits:2,maximumFractionDigits:2});
  const [ready,enable] = useState(false);
  const [path,select] = useState("locked");
  const [action,choose] = useState("sell");
  const [index,seek] = useState(0);
  const [playing,play] = useState(false);
  const [speed,rate] = useState(1);
  const rows = data.rows.filter(r => r.path === path);
  const row = rows.find(r => r.action === action)!;
  const events = row.days.flatMap((day,i) => day.events.map((event,j) => ({...event,day:i,slot:j})));
  const end = events.length-1;
  const point = events[index];
  const day = row.days[point.day];
  const delta = last(row).nav - last(rows[0]).nav;
  const equal = data.rows.filter(r => r.action===action && signature(r)===signature(row));
  const jump = (n:number) => { play(false); seek(n); };
  useEffect(()=>enable(true),[]);
  useEffect(()=>{
    if (!playing) return;
    if (index===end) { play(false); return; }
    const timer = window.setTimeout(()=>seek(index+1),1200/speed);
    return ()=>window.clearTimeout(timer);
  },[playing,index,speed,end]);
  const nextTrade = events.findIndex((e,i)=>i>index && e.filled>0);
  const nextBlock = events.findIndex((e,i)=>i>index && e.state!=="open" && e.slot===0);
  const time = new Intl.DateTimeFormat(locale,{timeZone:"Asia/Shanghai",month:"short",day:"numeric",hour:"2-digit",minute:"2-digit",hourCycle:"h23"});
  return <section id="exit-lab" className="decision-lab" data-hydrated={ready}>
    <h2>{t("title")}</h2>
    <p>{t("intro")}</p>
    <fieldset disabled={!ready}>
      <label>{t("market")}<select value={path} onChange={e=>{jump(0); select(e.target.value);}}>
        {paths.map(k=><option value={k} key={k}>{t(k)}</option>)}
      </select></label>
      <label>{t("action")}<select value={action} onChange={e=>{play(false); choose(e.target.value);}}>
        {rows.map(r=><option key={r.action} value={r.action}>{t(r.action)}</option>)}
      </select></label>
    </fieldset>
    <h3>{t("left")}</h3>
    <div className="exit-bars">
      {row.days.map((d,i)=><button key={i} disabled={!ready} aria-pressed={point.day===i} onClick={()=>jump(i*3+2)}>
        <b>{d.left}</b><span><i style={{height:d.left/10+"%"}}/></span>{t("day")}{i+1}{t("suffix")}
      </button>)}
    </div>
    <p aria-live="polite">{t("final")} <strong data-left={last(row).left}>{last(row).left}</strong> · {t("cash")} {money(last(row).cash)} · {t("value")} {money(last(row).nav)} · {t("fees")} {money(events.reduce((a,b)=>a+b.cost,0))}</p>
    <p>{t("group")} {equal.map(r=>t(r.path)).join(" / ")}</p>
    <h3>{t("compare")}</h3>
    <table><thead><tr>{["action","residual","value","difference"].map(k=><th key={k}>{t(k)}</th>)}</tr></thead>
      <tbody>{rows.map(r=><tr key={r.action}><th scope="row">
        <button disabled={!ready} aria-pressed={action===r.action} onClick={()=>{play(false);choose(r.action);}}>{t(r.action)}</button>
      </th><td>{last(r).left}</td><td>{money(last(r).nav)}</td><td>{money(last(r).nav-last(rows[0]).nav)}</td></tr>)}</tbody>
    </table>
    <p>{t("vs")} <strong>{money(delta)}</strong> · {t("scope")}</p>
    <h3>{t("replay")}</h3>
    <div className="exit-tape">
      <strong>{time.format(Number(BigInt(point.ts)/1000000n))} · {t(point.state)}</strong>
      <p>{t("quote")} {money(point.price)} · {t("volume")} {point.volume} · {t("order")} {day.order} · {t("fill")} <b data-fill={point.filled}>{point.filled}</b></p>
      <input type="range" disabled={!ready} aria-label={t("replay")} min={0} max={end} value={index} onChange={e=>jump(+e.target.value)}/>
      <div>
        <button disabled={!ready} onClick={()=>{if(index===end) seek(0); play(!playing);}}>{t(playing?"pause":"play")}</button>
        <button disabled={!ready} onClick={()=>rate(speed===1?2:1)} aria-label={t("speed")}>{speed}×</button>
        <button disabled={!ready||nextTrade<0} onClick={()=>jump(nextTrade)}>{t("trade")}</button>
        <button disabled={!ready||nextBlock<0} onClick={()=>jump(nextBlock)}>{t("block")}</button>
      </div>
      <p>{t("close")} · {t("residual")} {day.left} · {t("cash")} {money(day.cash)} · {t("value")} {money(day.nav)}</p>
    </div>
    <details><summary>{t("audit")}</summary>
      {Object.entries(row.checks).map(([k,v])=><p key={k}><strong>{t(v===null?"unknown":v?"pass":"fail")}</strong> · {t(k)}</p>)}
      <p>{t("rules")}</p>
    </details>
    <details><summary>{t("split")}</summary><p>{t("net")}</p>
      <table><thead><tr>{["strategy","request","internal","two","single"].map(k=><th key={k}>{t(k)}</th>)}</tr></thead>
        <tbody>{data.split.map(r=><tr key={r.name}><th scope="row">{r.name}</th><td>{r.request}</td><td>{r.internal}</td><td>{r.market}</td><td>{r.single}</td></tr>)}</tbody>
      </table><p>{t("tie")}</p>
    </details>
    <p><a href={route("lab",locale,"fills")}>{labels["fills.open"]} ↗</a></p>
  </section>;
}
