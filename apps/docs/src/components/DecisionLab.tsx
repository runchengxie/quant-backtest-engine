import { useState, useEffect } from "react";
import data from "../data/decision-lab.json";
import { editorial } from "../lib/editorial";
import "../styles/decision.css";

const axes = ["capital", "participation", "weight", "latency"] as const;
const options = (key: typeof axes[number]) => [...new Set(data.map(row => row[key]))];
type Row = typeof data[number];

function drawdown(row: Row) {
  let peak = row.capital * 100;
  return Math.max(...row.nav.map(v => {
    peak = Math.max(peak, v);
    return 1 - v / peak;
  }));
}

export default function DecisionLab({locale}: {locale:string}) {
  const e = editorial(locale);
  const t = (key:string) => e["lab." + key];
  const [ready, enable] = useState(false);
  useEffect(() => enable(true), []);
  const [config, change] = useState({capital:10000, participation:10, weight:100, latency:0});
  const [path, choose] = useState("rally");
  const rows = data.filter(row => axes.every(k => row[k] === config[k]));
  const selected = rows.find(r => r.path === path)!;
  const grid = data.filter(row => row.path === path && row.weight === config.weight && row.latency === config.latency);
  const money = (n:number) => (n/100).toLocaleString(locale, {minimumFractionDigits:2,maximumFractionDigits:2});
  const pct = (n:number) => n.toLocaleString(locale,{style:"percent", maximumFractionDigits:2});
  const gain = (row:Row) => row.nav[3] / (row.capital*100) - 1;
  const extent = Math.max(1,...rows.flatMap(row=>row.nav.map(v=>Math.abs(v-config.capital*100))));
  const y = (v:number) => 80 - 68*(v-config.capital*100)/extent;
  const base = selected.stages[0] - config.capital*100;
  const steps = [base,...selected.stages.slice(1).map((v,i)=>v-selected.stages[i])];
  const scale = Math.max(1,...steps.map(Math.abs));
  return <section className="decision-lab" id="decision-lab" data-hydrated={ready}>
    <fieldset disabled={!ready}>
      <legend>{t("controls")}</legend>
      {axes.map(k=><label key={k}>{t(k)}
        <select data-axis={k} value={config[k]} onChange={ev=>change({...config,[k]:Number(ev.target.value)})}>
          {options(k).map(v=><option key={v} value={v}>{v.toLocaleString(locale)}</option>)}
        </select></label>)}
    </fieldset>
    <p>{t("scope")}</p>
    <h3>{t("compare")}</h3>
    <div className="lab-plot">
      <span>{money(config.capital*100+extent)}</span>
      <span>{money(config.capital*100)}</span>
      <span>{money(config.capital*100-extent)}</span>
      <svg viewBox="0 0 400 160" preserveAspectRatio="none" aria-hidden="true">
        <path d="M0 12H400M0 80H400M0 148H400" stroke="var(--border)" strokeDasharray="4 4"/>
        {[...rows.filter(r=>r!==selected),selected].map(row=>
          <polyline key={row.path} fill="none" stroke={row===selected?"var(--accent)":"var(--muted)"}
            strokeWidth={row===selected?3:1} opacity={row===selected?1:.45} vectorEffect="non-scaling-stroke"
            points={[config.capital*100,...row.nav].map((v,i)=>i*100+","+y(v)).join(" ")}/>)}
      </svg>
      <div>{[t("start"),"1","2","3","4"].map(d=><span key={d}>{d}</span>)}</div>
    </div>
    <table><thead><tr>{["market","return","drawdown","fill"].map(k=><th key={k}>{t(k)}</th>)}</tr></thead>
      <tbody>{rows.map(r=><tr key={r.path} data-chosen={r===selected}>
        <th scope="row"><button type="button" disabled={!ready} aria-pressed={r===selected} onClick={()=>choose(r.path)}>{t(r.path)}</button></th>
        <td>{pct(gain(r))}</td><td>{pct(drawdown(r))}</td><td>{pct(r.filled/r.submitted)}</td></tr>)}</tbody>
    </table>
    <p aria-live="polite">{t(path)} · {t("end")} <strong data-end={selected.nav[3]}>{money(selected.nav[3])}</strong> · {t("shares")} {selected.filled} / {selected.submitted}</p>
    <h3>{t("why")}</h3>
    {steps.map((amount,i)=><div className="lab-step" key={i}>
      <span>{t("step"+i)}</span><span><i style={{width:Math.abs(amount)/scale*50+"%",left:(amount<0?50+amount/scale*50:50)+"%"}}/></span>
      <b>{amount>0?"+":""}{money(amount)}</b>
    </div>)}
    <p>{t("net")} <strong>{money(selected.nav[3]-config.capital*100)}</strong> · {t("order")}</p>
    <h3>{t("capacity")}</h3>
    <table><thead><tr><th>{t("capital")}</th>{options("participation").map(rate=><th key={rate}>{rate}%</th>)}</tr></thead>
      <tbody>{options("capital").map(cap=><tr key={cap}><th scope="row">{cap.toLocaleString(locale)}</th>
        {grid.filter(r=>r.capital===cap).map(r=><td key={r.participation}>
          <button disabled={!ready} aria-pressed={r.capital===config.capital && r.participation===config.participation}
            onClick={()=>change({...config,capital:cap,participation:r.participation})}
            style={{background:`color-mix(in srgb,var(--accent) ${Math.round(32*r.filled/r.submitted)}%,transparent)`}}>
            {pct(gain(r))} <small>{pct(r.filled/r.submitted)}</small>
          </button></td>)}</tr>)}</tbody>
    </table>
    <p>{t("legend")}</p>
    <details><summary>{t("assumptions")}</summary><p>{t("rules")}</p>
      <p>{t("daily")} {selected.nav.map(money).join(" → ")}</p>
    </details>
  </section>;
}
