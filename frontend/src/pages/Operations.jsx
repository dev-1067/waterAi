import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { conf, api, Badge, Bindu, CountUp, hhmm, Icon, kl, Loading, PageHead, pct, Stat, useApp, useLoad, when, ZONE_COLORS } from '../lib.jsx'
import { Columns, LineChart, NetworkMap } from '../viz.jsx'
import { PlanCards } from './Incidents.jsx'

export function Dashboard() {
  const { data, error, reload } = useLoad('/dashboard')
  const topo = useLoad('/topology')
  const { user } = useApp()
  const go = useNavigate()
  const [zone, setZone] = useState(null)
  if (!data) return <Loading error={error} />
  const worst = [...data.by_zone].sort((a, b) => b.open - a.open || b.total - a.total)[0]
  return (
    <>
      <PageHead title="Dashboard" sub={`Hello ${user.name.split(' ')[0]}. Here is the network right now.`}>
        <button className="btn ghost" onClick={reload}><Icon name="refresh" />Refresh</button>
        <Link className="btn primary" to="/app/lab"><Icon name="play" />Run a leak drill</Link>
      </PageHead>
      <div className="stats">
        <Stat label="Open incidents" tone={data.open ? 'warn' : 'good'} value={<CountUp value={data.open} />} note="need action" onClick={() => go('/app/incidents')} />
        <Stat label="Water saved" tone="accent" value={<CountUp value={data.saved_kl} suffix=" kL" />} note="simulated drills, checked by re-running" onClick={() => go('/app/incidents')} />
        <Stat label="Value of water saved" value={<CountUp value={data.saved_rupees} prefix="₹" />} note="at the tariff in Settings" onClick={() => go('/app/settings')} />
        <Stat label="Incidents logged" value={<CountUp value={data.total} />} note={`${data.repaired} repaired`} onClick={() => go('/app/incidents')} />
      </div>
      <div className="grid two-one">
        <section className="card">
          <div className="card-head"><h3>Network health</h3><span className="muted">Click a zone to highlight it</span></div>
          <div className="chips">
            {data.by_zone.map((z) => (
              <button key={z.zone} className={`chip ${zone === z.zone ? 'on' : ''}`} onClick={() => setZone(zone === z.zone ? null : z.zone)}>
                <i style={{ background: ZONE_COLORS[z.zone] }} />Zone {z.zone + 1}{z.open > 0 && <b>{z.open}</b>}
              </button>
            ))}
          </div>
          {topo.data ? <NetworkMap topo={topo.data} highlightZone={zone ?? (worst.open ? worst.zone : null)} height={420} /> : <Loading error={topo.error} />}
        </section>
        <div className="stack">
          <section className="card">
            <div className="card-head"><h3>Water saved, last 14 days</h3><span className="muted">kL per day</span></div>
            <Columns items={data.days.map((d) => ({ label: d.date.slice(0, 2), value: d.saved_kl }))} />
          </section>
          <section className="card grow">
            <div className="card-head"><h3>Activity</h3><Link to="/app/activity">View all</Link></div>
            <ul className="feed">
              {data.events.slice(0, 5).map((e) => <li key={e.id}><span className="dot" /><span><b>{e.who}</b> {e.action}{e.incident_id ? <> on <Link to={`/app/incidents/${e.incident_id}`}>#{e.incident_id}</Link></> : ''}<small>{when(e.ts)}</small></span></li>)}
            </ul>
          </section>
        </div>
      </div>
      <section className="card">
        <div className="card-head"><h3>Latest incidents</h3><Link to="/app/incidents">All incidents</Link></div>
        <div className="table-wrap"><table>
          <thead><tr><th>#</th><th>Raised</th><th>Zone</th><th>Confidence</th><th>Water saved</th><th>Crew</th><th>Status</th></tr></thead>
          <tbody>{data.recent.map((r) => (
            <tr key={r.id} className="click" onClick={() => go(`/app/incidents/${r.id}`)}>
              <td><Link to={`/app/incidents/${r.id}`}>#{r.id}</Link></td><td>{when(r.created)}</td><td>Zone {r.zone + 1}</td><td>{conf(r.confidence)}</td><td>{kl(r.saved_litres)}</td><td>{r.assignee || '—'}</td><td><Badge status={r.status} /></td>
            </tr>))}</tbody>
        </table></div>
        {!data.recent.length && <p className="empty">No incidents yet. Run a leak drill.</p>}
      </section>
    </>
  )
}

export function LeakLab() {
  const [params] = useSearchParams()
  const topo = useLoad('/topology')
  const { toast, user } = useApp()
  const start = params.get('junction')
  const [cfg, set] = useState({ mode: start ? 'junction' : 'random', junction: start || '', size: 0, start: 6, noise: 1, dead: '' })
  const [result, setResult] = useState(null)
  const [step, setStep] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [busy, setBusy] = useState(false)
  const announced = useRef(false)

  useEffect(() => {
    if (!playing || !result) return
    if (step >= result.timeline.length - 1) { setPlaying(false); return }
    const id = setTimeout(() => setStep(step + 1), 650)
    return () => clearTimeout(id)
  }, [playing, step, result])
  useEffect(() => {
    if (result?.alarm && !announced.current && result.timeline[step].hour >= result.alarm.hour) {
      announced.current = true
      toast(`Leak alarm: zone ${result.alarm.zone + 1} at ${hhmm(result.alarm.hour)}`, 'bad')
    }
  }, [step, result, toast])

  const run = async () => {
    setBusy(true)
    try {
      const body = { mode: cfg.mode, noise: cfg.noise }
      if (cfg.mode === 'junction') body.junction = cfg.junction
      if (cfg.mode !== 'none') { body.start_hour = cfg.start; if (cfg.size) body.area_m2 = cfg.size }
      if (cfg.dead) body.dead_logger = cfg.dead
      const r = await api('/simulate', { method: 'POST', body })
      announced.current = false
      setResult(r); setStep(0); setPlaying(true)
    } catch (e) { toast(e.message, 'bad') } finally { setBusy(false) }
  }

  if (!topo.data) return <Loading error={topo.error} />
  const now = result?.timeline[step]
  const alarmed = result?.alarm && now && now.hour >= result.alarm.hour
  const done = result && step === result.timeline.length - 1
  const junctions = topo.data.nodes.filter((n) => n.type === 'Junction')
  return (
    <>
      <PageHead title="Leak Lab" sub="Simulate a day on the network and watch the model react, check by check.">
        <button className="btn primary" onClick={run} disabled={busy || (cfg.mode === 'junction' && !cfg.junction)}>{busy ? <span className="spinner" /> : <Icon name="play" />}Run the day</button>
      </PageHead>
      <section className="card controls">
        <div className="field"><span>Scenario</span>
          <div className="seg">{[['random', 'Random leak'], ['junction', 'Pick the spot'], ['none', 'No leak']].map(([k, l]) => <button key={k} className={cfg.mode === k ? 'on' : ''} onClick={() => set({ ...cfg, mode: k })}>{l}</button>)}</div></div>
        <label className="field"><span>Junction (or click the map)</span>
          <select value={cfg.junction} disabled={cfg.mode !== 'junction'} onChange={(e) => set({ ...cfg, junction: e.target.value })}>
            <option value="">Choose…</option>{junctions.map((n) => <option key={n.id} value={n.id}>{n.id} (zone {n.zone + 1})</option>)}</select></label>
        <label className="field"><span>Leak size: {cfg.size ? `${(cfg.size * 1e4).toFixed(0)} cm² hole` : 'random'}</span>
          <input type="range" min="0" max="0.012" step="0.0002" value={cfg.size} disabled={cfg.mode === 'none'} onChange={(e) => set({ ...cfg, size: Number(e.target.value) })} /></label>
        <label className="field"><span>Leak starts at {hhmm(cfg.start)}</span>
          <input type="range" min="0" max="16" step="1" value={cfg.start} disabled={cfg.mode === 'none'} onChange={(e) => set({ ...cfg, start: Number(e.target.value) })} /></label>
        <label className="field"><span>Sensor noise ×{cfg.noise}</span>
          <input type="range" min="0.5" max="3" step="0.5" value={cfg.noise} onChange={(e) => set({ ...cfg, noise: Number(e.target.value) })} /></label>
        <label className="field"><span>Dead logger (stress test)</span>
          <select value={cfg.dead} onChange={(e) => set({ ...cfg, dead: e.target.value })}><option value="">All working</option>{topo.data.loggers.map((l) => <option key={l} value={l}>Logger at {l}</option>)}</select></label>
      </section>

      <div className="grid two-one">
        <section className="card">
          <div className="card-head"><h3>Network</h3>
            {result && <div className="player">
              <button className="icon-btn" onClick={() => { if (done) setStep(0); setPlaying(!playing) }} aria-label={playing ? 'Pause' : 'Play'}><Icon name={playing ? 'pause' : 'play'} /></button>
              <input type="range" aria-label="Time of day" min="0" max={result.timeline.length - 1} value={step} onChange={(e) => { setPlaying(false); setStep(Number(e.target.value)) }} />
              <b>{hhmm(now.hour)}</b></div>}
          </div>
          <NetworkMap topo={topo.data} height={460}
            highlightZone={alarmed ? result.alarm.zone : null}
            valves={alarmed && done ? result.alarm.plans[0].valves : []}
            leak={result ? (now.leaking ? result.truth.leak : null) : cfg.mode === 'junction' ? cfg.junction : null}
            suspects={alarmed ? result.alarm.suspects.slice(0, 3).map((s) => s.junction) : []}
            drops={now?.pressure_drop} loggers={result?.loggers}
            onPick={(p) => p.kind === 'node' && p.type === 'Junction' && set({ ...cfg, mode: 'junction', junction: p.id })} />
          <div className="legend"><span><i className="k-logger" />Pressure logger</span><span><i className="k-leak" />True leak</span><span><i className="k-suspect" />Model suspects</span><span><i className="k-drop" />Pressure drop</span><span><i className="k-valve" />Valve to close</span></div>
        </section>
        <div className="stack">
          <section className={`card verdict ${alarmed ? 'bad' : result ? 'good' : ''}`}>
            <Bindu size={56} mood={alarmed ? 'alert' : 'calm'} />
            {!result && <div><h3>Ready</h3><p>Choose a scenario and run the day.</p></div>}
            {result && !alarmed && <div><h3>{now.flagged ? 'Abnormal reading, confirming' : 'No alarm'}</h3><p>Leak probability {conf(now.probability)} at {hhmm(now.hour)}</p></div>}
            {alarmed && <div><h3>Leak in zone {result.alarm.zone + 1}</h3><p>Confirmed {hhmm(result.alarm.hour)} · zone confidence {conf(result.alarm.confidence)}</p></div>}
          </section>
          <section className="card">
            <div className="card-head"><h3>Leak probability</h3></div>
            {result ? <LineChart height={260} labels={result.timeline.map((x) => `${x.hour}h`)} upto={step} threshold={result.threshold} format={(v) => pct(v, 0)}
              series={[{ name: 'Model', color: 'var(--accent)', values: result.timeline.map((x) => x.probability), area: true },
                { name: 'Truth', color: 'var(--bad)', values: result.timeline.map((x) => (x.leaking ? 1 : 0)), dash: '5 5' }]} />
              : <p className="empty">The chart fills in as the day plays.</p>}
          </section>
          {alarmed && <section className="card">
            <div className="card-head"><h3>Most likely junctions</h3></div>
            <ol className="suspects">{result.alarm.suspects.map((s) => <li key={s.junction}><span>Junction {s.junction}</span><span className="bar-track"><span className="bar-fill" style={{ width: pct(s.confidence) }} /></span><b>{conf(s.confidence)}</b></li>)}</ol>
          </section>}
        </div>
      </div>

      {done && result.alarm && <section className="card">
        <div className="card-head"><h3>Isolation options</h3>
          {result.incident_id ? <Link className="btn primary" to={`/app/incidents/${result.incident_id}`}>Open incident #{result.incident_id}<Icon name="arrow" /></Link>
            : <span className="muted">{user.role === 'viewer' ? 'Viewers can simulate but not raise incidents.' : ''}</span>}</div>
        <PlanCards plans={result.alarm.plans} noAction={result.no_action_litres} />
      </section>}
      {done && <section className="card truth">
        <h3>What really happened</h3>
        <p>{result.truth.leak
          ? <>A leak of about {result.truth.flow_lps.toFixed(0)} L/s began at {hhmm(result.truth.start_hour)} at junction {result.truth.leak} (zone {result.truth.zone + 1}). {result.alarm ? (result.alarm.zone === result.truth.zone ? 'The model picked the right zone.' : `The model picked zone ${result.alarm.zone + 1}, which is wrong.`) : 'The model missed it.'}</>
          : <>There was no leak. {result.alarm ? 'The model raised a false alarm.' : 'The model stayed quiet, as it should.'}</>}</p>
      </section>}
    </>
  )
}

export function LiveNode() {
  const topo = useLoad('/topology')
  const { user, toast } = useApp()
  const [running, setRunning] = useState(false)
  const [log, setLog] = useState([])
  const [cfg, set] = useState({ mode: 'random', seed: 4217 })
  const allowed = user.role !== 'viewer'

  useEffect(() => {
    if (!running) return
    if (log.length >= 11) { setRunning(false); return }
    const id = setTimeout(async () => {
      try {
        const r = await api(`/live/demo?check=${log.length}`, { method: 'POST', body: cfg })
        setLog((l) => [...l, r])
        if (r.confirmed && !log.some((x) => x.confirmed)) toast(`Node reports a leak in zone ${r.zone + 1}`, 'bad')
      } catch (e) { toast(e.message, 'bad'); setRunning(false) }
    }, log.length ? 900 : 50)
    return () => clearTimeout(id)
  }, [running, log, cfg, toast])

  const last = log[log.length - 1]
  const alarm = log.find((x) => x.confirmed)
  const begin = (mode) => { set({ mode, seed: Math.floor(Math.random() * 1e6) }); setLog([]); setRunning(true) }
  return (
    <>
      <PageHead title="Live Node" sub="A virtual field gateway sends one packet per check to the same API a real device would use.">
        <button className="btn ghost" disabled={!allowed || running} onClick={() => begin('none')}>Stream a normal day</button>
        <button className="btn primary" disabled={!allowed || running} onClick={() => begin('random')}><Icon name="play" />Stream a leak day</button>
        {running && <button className="btn ghost" onClick={() => setRunning(false)}><Icon name="pause" />Stop</button>}
      </PageHead>
      {!allowed && <div className="note">Viewers can watch but not start the virtual node.</div>}
      <div className="stats">
        <Stat label="Node" value={running ? 'Streaming' : log.length ? 'Idle' : 'Offline'} tone={running ? 'good' : ''} note="virtual-node-1 (simulated)" />
        <Stat label="Packets sent" value={`${log.length} / 11`} note="one per 2-hour check" />
        <Stat label="Leak probability" value={last ? conf(last.probability) : '—'} tone={last?.flagged ? 'warn' : ''} note={last ? `at ${hhmm(last.hour)}` : 'waiting'} />
        <Stat label="Alarm" value={alarm ? `Zone ${alarm.zone + 1}` : 'None'} tone={alarm ? 'bad' : 'good'} note={alarm ? `confirmed ${hhmm(alarm.hour)}` : 'two checks needed'} />
      </div>
      <div className="grid two-one">
        <section className="card">
          <div className="card-head"><h3>Network seen by the node</h3></div>
          {topo.data ? <NetworkMap topo={topo.data} highlightZone={alarm ? alarm.zone : null} leak={alarm ? last.true_leak : null} show={{ zones: true, loggers: true, meters: true }} height={460} /> : <Loading error={topo.error} />}
        </section>
        <section className="card terminal">
          <div className="card-head"><h3>Packets</h3><code>POST /api/ingest</code></div>
          <div className="packets">
            {[...log].reverse().map((p) => <pre key={p.check} className={p.confirmed ? 'bad' : p.flagged ? 'warn' : ''}>{`${hhmm(p.hour)}  p(leak)=${p.probability.toFixed(3)}${p.confirmed ? `  ALARM zone ${p.zone + 1}` : p.flagged ? '  watching' : ''}\npressure m  ${p.packet.pressures.join(' ')} …\nflow L/s (sign = direction)  ${p.packet.flows_lps.join(' ')} …`}</pre>)}
            {!log.length && <p className="empty">Start a stream to see packets arrive.</p>}
          </div>
        </section>
      </div>
      <section className="card">
        <h3>From virtual to real</h3>
        <p className="muted">A field gateway would send the same JSON with its device key (Settings, admin only). Replacing the virtual node needs pressure loggers, district meters, calibration against the utility's own network model and retraining on its data.</p>
      </section>
    </>
  )
}
