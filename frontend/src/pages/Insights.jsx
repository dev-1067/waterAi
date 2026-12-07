import { useState } from 'react'
import { api, Card, Icon, KINDS, Kpis, kl, Loading, num, PageHead, pct, Seg, Tabs, useApp, useLoad, ZONE_COLORS } from '../lib.jsx'
import { Bars, Columns, LineChart } from '../viz.jsx'

const InsightTabs = () => <Tabs items={[['/app/insights', 'Impact', true], ['/app/insights/models', 'Model results'], ['/app/insights/planner', 'Sensor planner']]} />
const minutes = (m) => (m == null ? '—' : m < 90 ? `${Math.round(m)} min` : `${(m / 60).toFixed(1)} h`)

export function Impact() {
  const { data, error } = useLoad('/analytics', 20000)
  if (!data) return <Loading error={error} />
  return (
    <>
      <PageHead title="Insights" sub="What the system has saved and how fast the team responds. Includes the sample history shown on first run.">
        <InsightTabs />
        <button className="btn" onClick={() => window.print()}><Icon name="print" />Print impact report</button>
      </PageHead>
      <Kpis items={[
        { label: 'Water saved', tone: 'accent', value: kl(data.saved_litres), note: 'from re-simulated isolation plans' },
        { label: 'Value', value: `₹${num(data.saved_rupees)}`, note: `at ₹${data.water_cost_per_kl} per kL (assumption)` },
        { label: 'Daily needs covered', value: num(data.person_days), note: `person-days at ${data.litres_per_person} L each` },
        { label: 'Incidents', value: data.incidents, note: `${data.false_alarms} dismissed as false alarm` },
        { label: 'Alarm to approval', value: minutes(data.response[0].median_minutes), note: `median of ${data.response[0].count}` },
      ]} />
      <div className="grid halves">
        <Card title="Water saved by week" aside={<span className="muted">kL, last 8 weeks</span>}>
          <Columns height={220} items={data.weeks.map((w) => ({ label: w.label, value: w.saved_kl }))} />
        </Card>
        <Card title="Response times" aside={<span className="muted">median, from the audit trail</span>}>
          <ol className="timeline">{data.response.map((s) => <li key={s.step}><span>{s.step}</span><b>{minutes(s.median_minutes)}</b><small>{s.count} incident{s.count === 1 ? '' : 's'}</small></li>)}</ol>
          <p className="muted">A utility's own baseline would be measured during a pilot; none is claimed here.</p>
        </Card>
        <Card title="Where the water was saved">
          <Bars format={(v) => `${num(v)} kL`} items={data.by_zone.map((z) => ({ label: `Zone ${z.zone + 1}`, value: z.saved_kl, color: ZONE_COLORS[z.zone] }))} />
        </Card>
        <div className="stack">
          <Card title="Leak size mix" aside={<span className="muted">by estimated rate</span>}>
            <Bars format={(v) => v} items={data.by_priority.map((p) => ({ label: { P1: 'P1 large', P2: 'P2 medium', P3: 'P3 small' }[p.priority], value: p.n, color: { P1: 'var(--bad)', P2: 'var(--warn)', P3: 'var(--accent)' }[p.priority] }))} />
          </Card>
          <Card title="Resident reports">
            <div className="table-wrap"><table><thead><tr><th>Problem</th><th>Reports</th><th>Matched an alarm</th></tr></thead>
              <tbody>{data.report_kinds.map((k) => <tr key={k.kind}><td>{KINDS[k.kind]}</td><td>{k.n}</td><td>{k.matched}</td></tr>)}</tbody></table></div>
          </Card>
        </div>
      </div>
    </>
  )
}

export function Models() {
  const { data, error } = useLoad('/metrics')
  const [name, setName] = useState(null)
  if (!data) return <Loading error={error} />
  const m = data.layouts[name || data.active], t = m.test
  // Zoom the curve to the range the scores actually cover.
  const low = Math.max(0, Math.floor(Math.min(...(m.history || []).flatMap((h) => [h.val_detect, h.val_zone]), 0.9) * 10) / 10)
  const rivals = Object.entries(data.baselines).filter(([, v]) => v && typeof v === 'object')
  return (
    <>
      <PageHead title="Insights" sub={`${m.model || 'One network, three answers.'} Trained on ${m.train_days.toLocaleString('en-IN')} simulated days, scored on ${m.test_days.toLocaleString('en-IN')} days it never saw.`}>
        <InsightTabs />
        <Seg label="Sensor layout" value={m.layout} onChange={setName} options={Object.keys(data.layouts).map((k) => [k, k])} />
      </PageHead>
      <Kpis items={[
        { label: 'Leak / no leak accuracy', tone: 'accent', value: pct(t.single_check.accuracy), note: `precision ${pct(t.single_check.precision)} · recall ${pct(t.single_check.recall)}` },
        { label: 'Right zone, first guess', tone: 'accent', value: pct(t.zone_top1), note: `top two ${pct(t.zone_top2)} · random guess 10%` },
        { label: 'Leak events caught', value: pct(t.events_caught), note: `false alarm on ${pct(t.false_alarm_days)} of leak-free days` },
        { label: 'Exact junction in top 5', value: pct(t.junction_top5), note: `first guess ${pct(t.junction_top1)} · hardest task` },
      ]} />
      <div className="grid halves">
        <Card title="Training curve (validation)" aside={<span className="muted">{m.epochs} epochs</span>}>
          {m.history ? <LineChart height={260} min={low} max={1} labels={m.history.map((h) => h.epoch)} format={(v) => pct(v, 0)}
            series={[{ name: 'Leak detection', color: 'var(--accent)', values: m.history.map((h) => h.val_detect) }, { name: 'Zone', color: 'var(--warn)', values: m.history.map((h) => h.val_zone) }]} /> : <p className="empty">No curve stored.</p>}
        </Card>
        <Card title="Compared with simpler methods" aside={<span className="muted">leak / no leak, same test days, 20 loggers + meters</span>}>
          <Bars max={1} format={(v) => pct(v)} color="var(--muted)" items={rivals.map(([k, v]) => ({ label: k, value: v.detect, color: k.startsWith('JalRakshak') ? 'var(--accent)' : undefined, strong: k.startsWith('JalRakshak') }))} />
          <p className="muted">The physics-based inputs do much of the work, so simpler methods come close on some measures.</p>
        </Card>
        <Card title="Leaks flagged, by size">
          <Bars max={1} format={(v) => pct(v)} items={Object.entries(t.recall_by_size).map(([k, v]) => ({ label: k, value: v }))} />
          <p className="muted">Tiny leaks sit close to sensor noise and normal demand swings. Resident reports are the second net for them.</p>
        </Card>
        <Card title="Stress tests">
          {m.stress ? <div className="table-wrap"><table>
            <thead><tr><th>Condition</th><th>Detection</th><th>Zone</th></tr></thead>
            <tbody>
              <tr><td>Normal</td><td>{pct(t.single_check.accuracy)}</td><td>{pct(t.zone_top1)}</td></tr>
              {[['double_noise', 'Double sensor noise'], ['one_logger_dead', 'One logger dead'], ['demand_x2', 'Demand swings 2× wilder'], ['demand_x3', 'Demand swings 3× wilder']].map(([k, l]) => m.stress[k] && <tr key={k}><td>{l}</td><td>{pct(m.stress[k].detect)}</td><td>{pct(m.stress[k].zone_top1)}</td></tr>)}
            </tbody></table></div> : <p className="empty">Not run for this layout.</p>}
          <p className="muted">All figures come from simulation. A real pipeline will differ until the model is retrained on its data.</p>
        </Card>
        <Card title="Alarm rule">
          <div className="table-wrap"><table>
            <thead><tr><th>Rule</th><th>Accuracy</th><th>Precision</th><th>Recall</th></tr></thead>
            <tbody>{[['Single check', t.single_check], ['Two checks in a row (used)', t.confirmed]].map(([l, x]) => <tr key={l}><td>{l}</td><td>{pct(x.accuracy)}</td><td>{pct(x.precision)}</td><td>{pct(x.recall)}</td></tr>)}</tbody></table></div>
          <p className="muted">Waiting for a second check cuts false alarms and delays the alarm by one reading.</p>
        </Card>
      </div>
    </>
  )
}

export function Planner() {
  const m = useLoad('/metrics')
  const s = useLoad('/settings')
  const { user, toast } = useApp()
  const [cost, setCost] = useState(null)
  const [budget, setBudget] = useState(60)
  if (!m.data || !s.data) return <Loading error={m.error || s.error} />
  const price = cost || { p: s.data.pressure_logger_cost, f: s.data.flow_meter_cost }
  const rows = Object.values(m.data.layouts).map((x) => ({ ...x, capex: x.pressure_loggers * price.p + x.flow_meters * price.f }))
  // Cheapest layout within half a point of the best affordable one: paying more for noise is no advice.
  const within = rows.filter((r) => r.capex <= budget * 1e5)
  const top = Math.max(...within.map((r) => r.test.zone_top1))
  const best = within.filter((r) => r.test.zone_top1 >= top - 0.005).sort((a, b) => a.capex - b.capex)[0]
  const lakh = (v) => `₹${(v / 1e5).toFixed(1)} lakh`
  const use = async (layout) => {
    try { await api('/settings', { method: 'PUT', body: { layout } }); toast(`Now running layout ${layout}`); m.reload(); s.reload() } catch (e) { toast(e.message, 'bad') }
  }
  return (
    <>
      <PageHead title="Insights" sub="What does each extra instrument buy? Every accuracy here was measured by training a model for that layout."><InsightTabs /></PageHead>
      <section className="card planner-controls">
        <label className="field"><span>Price of a pressure logger (₹)</span><input type="number" min="0" value={price.p} onChange={(e) => setCost({ ...price, p: Number(e.target.value) })} /></label>
        <label className="field"><span>Price of a district flow meter (₹)</span><input type="number" min="0" value={price.f} onChange={(e) => setCost({ ...price, f: Number(e.target.value) })} /></label>
        <label className="field"><span>Your budget<b>₹{budget} lakh</b></span><input type="range" aria-label="Budget" min="2" max="100" value={budget} onChange={(e) => setBudget(Number(e.target.value))} /></label>
        <div className="note">{best ? <>Best value within budget: <b>{best.layout}</b> ({pct(best.test.zone_top1)} zone accuracy, {lakh(best.capex)}).</> : 'No measured layout fits this budget.'}<br /><small>Prices are editable assumptions, not quotations.</small></div>
      </section>
      <div className="grid halves">
        <Card title="Right zone, first guess"><Bars max={1} format={(v) => pct(v)} items={rows.map((r) => ({ label: r.layout, value: r.test.zone_top1 }))} /></Card>
        <Card title="Leak / no leak accuracy"><Bars max={1} format={(v) => pct(v)} color="var(--warn)" items={rows.map((r) => ({ label: r.layout, value: r.test.single_check.accuracy }))} /></Card>
      </div>
      <Card><div className="table-wrap"><table>
        <thead><tr><th>Layout</th><th>Loggers</th><th>Flow meters</th><th>Estimated cost</th><th>Detection</th><th>Zone</th><th>Events caught</th><th /></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.layout} className={best?.layout === r.layout ? 'highlight' : ''}>
            <td><b>{r.layout}</b></td><td>{r.pressure_loggers}</td><td>{r.flow_meters}</td><td>{lakh(r.capex)}</td><td>{pct(r.test.single_check.accuracy)}</td><td>{pct(r.test.zone_top1)}</td><td>{pct(r.test.events_caught)}</td>
            <td>{m.data.active === r.layout ? <span className="badge s-repaired">running</span> : user.role === 'admin' ? <button className="btn sm" onClick={() => use(r.layout)}>Use this</button> : null}</td>
          </tr>))}</tbody>
      </table></div></Card>
    </>
  )
}
