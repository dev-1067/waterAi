import { useState } from 'react'
import { api, Loading, PageHead, pct, Stat, useApp, useLoad } from '../lib.jsx'
import { Bars, LineChart } from '../viz.jsx'

export function Models() {
  const { data, error } = useLoad('/metrics')
  const [name, setName] = useState(null)
  if (!data) return <Loading error={error} />
  const m = data.layouts[name || data.active], t = m.test
  // Zoom the curve to the range the scores actually cover.
  const low = Math.max(0, Math.floor(Math.min(...(m.history || []).flatMap((h) => [h.val_detect, h.val_zone]), 0.9) * 10) / 10)
  return (
    <>
      <PageHead title="Models" sub={`One network, three answers. Trained on ${m.train_days.toLocaleString('en-IN')} simulated days, scored on ${m.test_days.toLocaleString('en-IN')} days it never saw.`}>
        <div className="seg">{Object.keys(data.layouts).map((k) => <button key={k} className={m.layout === k ? 'on' : ''} onClick={() => setName(k)}>{k}</button>)}</div>
      </PageHead>
      <div className="stats">
        <Stat label="Leak / no leak accuracy" tone="accent" value={pct(t.single_check.accuracy)} note={`precision ${pct(t.single_check.precision)} · recall ${pct(t.single_check.recall)}`} />
        <Stat label="Right zone (first guess)" tone="accent" value={pct(t.zone_top1)} note={`top two ${pct(t.zone_top2)} · random guess 10%`} />
        <Stat label="Leak events caught" value={pct(t.events_caught)} note={`false alarm on ${pct(t.false_alarm_days)} of leak-free days`} />
        <Stat label="Exact junction in top 5" value={pct(t.junction_top5)} note={`first guess ${pct(t.junction_top1)} · hardest task`} />
      </div>
      <div className="grid halves">
        <section className="card">
          <div className="card-head"><h3>Training curve (validation)</h3><span className="muted">{m.epochs} epochs</span></div>
          {m.history ? <LineChart height={260} min={low} max={1} labels={m.history.map((h) => h.epoch)} format={(v) => pct(v, 0)}
            series={[{ name: 'Leak detection', color: 'var(--accent)', values: m.history.map((h) => h.val_detect) }, { name: 'Zone', color: 'var(--warn)', values: m.history.map((h) => h.val_zone) }]} /> : <p className="empty">No curve stored.</p>}
        </section>
        <section className="card">
          <div className="card-head"><h3>Leaks flagged, by size</h3></div>
          <Bars max={1} format={(v) => pct(v)} items={Object.entries(t.recall_by_size).map(([k, v]) => ({ label: k, value: v }))} />
          <p className="muted">Tiny leaks sit close to sensor noise and normal demand swings. Together with unpredictable demand, that is the main limit.</p>
        </section>
        <section className="card">
          <div className="card-head"><h3>Alarm rule</h3></div>
          <div className="table-wrap"><table>
            <thead><tr><th>Rule</th><th>Accuracy</th><th>Precision</th><th>Recall</th></tr></thead>
            <tbody>
              {[['Single check', t.single_check], ['Two checks in a row (used)', t.confirmed]].map(([l, x]) => <tr key={l}><td>{l}</td><td>{pct(x.accuracy)}</td><td>{pct(x.precision)}</td><td>{pct(x.recall)}</td></tr>)}
            </tbody></table></div>
          <p className="muted">Waiting for a second check cuts false alarms and delays the alarm by one reading.</p>
        </section>
        <section className="card">
          <div className="card-head"><h3>Stress tests</h3></div>
          {m.stress ? <div className="table-wrap"><table>
            <thead><tr><th>Condition</th><th>Detection</th><th>Zone</th></tr></thead>
            <tbody>
              <tr><td>Normal</td><td>{pct(t.single_check.accuracy)}</td><td>{pct(t.zone_top1)}</td></tr>
              <tr><td>Double sensor noise</td><td>{pct(m.stress.double_noise.detect)}</td><td>{pct(m.stress.double_noise.zone_top1)}</td></tr>
              <tr><td>One logger dead</td><td>{pct(m.stress.one_logger_dead.detect)}</td><td>{pct(m.stress.one_logger_dead.zone_top1)}</td></tr>
              {[['demand_x2', 'Demand swings 2× wilder'], ['demand_x3', 'Demand swings 3× wilder']].map(([k, l]) => m.stress[k] && <tr key={k}><td>{l}</td><td>{pct(m.stress[k].detect)}</td><td>{pct(m.stress[k].zone_top1)}</td></tr>)}
            </tbody></table></div> : <p className="empty">Not run for this layout.</p>}
          <p className="muted">All figures come from simulation. A real pipeline will differ until the model is retrained on its data.</p>
        </section>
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
  const affordable = within.filter((r) => r.test.zone_top1 >= top - 0.005).sort((a, b) => a.capex - b.capex)[0]
  const lakh = (v) => `₹${(v / 1e5).toFixed(1)} lakh`
  const use = async (layout) => {
    try { await api('/settings', { method: 'PUT', body: { layout } }); toast(`Now running layout ${layout}`); m.reload(); s.reload() } catch (e) { toast(e.message, 'bad') }
  }
  return (
    <>
      <PageHead title="Sensor Planner" sub="What does each extra instrument buy? Every accuracy here was measured by training a model for that layout." />
      <section className="card controls">
        <label className="field"><span>Price of a pressure logger (₹)</span><input type="number" min="0" value={price.p} onChange={(e) => setCost({ ...price, p: Number(e.target.value) })} /></label>
        <label className="field"><span>Price of a district flow meter (₹)</span><input type="number" min="0" value={price.f} onChange={(e) => setCost({ ...price, f: Number(e.target.value) })} /></label>
        <label className="field"><span>Your budget: ₹{budget} lakh</span><input type="range" min="2" max="100" value={budget} onChange={(e) => setBudget(Number(e.target.value))} /></label>
        <div className="note">{affordable ? <>Best value within budget: <b>{affordable.layout}</b> ({pct(affordable.test.zone_top1)} zone accuracy, {lakh(affordable.capex)}).</> : 'No measured layout fits this budget.'}<br /><small>Prices are editable assumptions, not quotations.</small></div>
      </section>
      <div className="grid halves">
        <section className="card"><div className="card-head"><h3>Right zone, first guess</h3></div><Bars max={1} format={(v) => pct(v)} items={rows.map((r) => ({ label: r.layout, value: r.test.zone_top1 }))} /></section>
        <section className="card"><div className="card-head"><h3>Leak / no leak accuracy</h3></div><Bars max={1} format={(v) => pct(v)} color="var(--warn)" items={rows.map((r) => ({ label: r.layout, value: r.test.single_check.accuracy }))} /></section>
      </div>
      <section className="card"><div className="table-wrap"><table>
        <thead><tr><th>Layout</th><th>Loggers</th><th>Flow meters</th><th>Estimated cost</th><th>Detection</th><th>Zone</th><th>Events caught</th><th /></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.layout} className={affordable?.layout === r.layout ? 'highlight' : ''}>
            <td><b>{r.layout}</b></td><td>{r.pressure_loggers}</td><td>{r.flow_meters}</td><td>{lakh(r.capex)}</td><td>{pct(r.test.single_check.accuracy)}</td><td>{pct(r.test.zone_top1)}</td><td>{pct(r.test.events_caught)}</td>
            <td>{m.data.active === r.layout ? <span className="badge s-repaired">running</span> : user.role === 'admin' ? <button className="btn ghost sm" onClick={() => use(r.layout)}>Use this</button> : null}</td>
          </tr>))}</tbody>
      </table></div></section>
    </>
  )
}
