import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, Card, conf, hhmm, Icon, Kpis, Loading, num, PageHead, pct, Priority, Seg, Tabs, useApp, useLoad } from '../lib.jsx'
import { Evidence, LineChart, NetworkMap } from '../viz.jsx'
import { PlanCards } from './Incidents.jsx'

const LabTabs = () => <Tabs items={[['/app/lab', 'Leak drill', true], ['/app/lab/live', 'Live sensor node']]} />

export function Drill() {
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
      <PageHead title="Leak Lab" sub="Break a pipe in the digital twin and watch the model react, check by check.">
        <LabTabs />
      </PageHead>
      <div className="grid lab">
        <Card title="Scenario" className="controls">
          <Seg label="Scenario" value={cfg.mode} onChange={(mode) => set({ ...cfg, mode })} options={[['random', 'Random leak'], ['junction', 'Pick the spot'], ['none', 'No leak']]} />
          <label className="field"><span>Junction (or click the map)</span>
            <select value={cfg.junction} disabled={cfg.mode !== 'junction'} onChange={(e) => set({ ...cfg, junction: e.target.value })}>
              <option value="">Choose…</option>{junctions.map((n) => <option key={n.id} value={n.id}>{n.id} (zone {n.zone + 1})</option>)}</select></label>
          <label className="field"><span>Leak size<b>{cfg.size ? `${(cfg.size * 1e4).toFixed(0)} cm² hole` : 'random'}</b></span>
            <input type="range" aria-label="Leak size" min="0" max="0.012" step="0.0002" value={cfg.size} disabled={cfg.mode === 'none'} onChange={(e) => set({ ...cfg, size: Number(e.target.value) })} /></label>
          <label className="field"><span>Leak starts<b>{hhmm(cfg.start)}</b></span>
            <input type="range" aria-label="Leak start hour" min="0" max="16" step="1" value={cfg.start} disabled={cfg.mode === 'none'} onChange={(e) => set({ ...cfg, start: Number(e.target.value) })} /></label>
          <label className="field"><span>Sensor noise<b>×{cfg.noise}</b></span>
            <input type="range" aria-label="Sensor noise" min="0.5" max="3" step="0.5" value={cfg.noise} onChange={(e) => set({ ...cfg, noise: Number(e.target.value) })} /></label>
          <label className="field"><span>Dead logger (stress test)</span>
            <select value={cfg.dead} onChange={(e) => set({ ...cfg, dead: e.target.value })}><option value="">All working</option>{topo.data.loggers.map((l) => <option key={l} value={l}>Logger at {l}</option>)}</select></label>
          <button className="btn primary wide lg" onClick={run} disabled={busy || (cfg.mode === 'junction' && !cfg.junction)}>{busy ? <span className="spinner" /> : <Icon name="play" />}Run the day</button>
        </Card>

        <div className="stack">
          <Card title="Digital twin"
                aside={result && <div className="player">
                  <button className="icon-btn" onClick={() => { if (done) setStep(0); setPlaying(!playing) }} aria-label={playing ? 'Pause' : 'Play'}><Icon name={playing ? 'pause' : 'play'} /></button>
                  <input type="range" aria-label="Time of day" min="0" max={result.timeline.length - 1} value={step} onChange={(e) => { setPlaying(false); setStep(Number(e.target.value)) }} />
                  <b>{hhmm(now.hour)}</b></div>}>
            <NetworkMap topo={topo.data} height="clamp(340px, 48vh, 560px)"
              highlightZone={alarmed ? result.alarm.zone : null}
              valves={alarmed && done ? result.alarm.plans[0].valves : []}
              leak={result ? (now.leaking ? result.truth.leak : null) : cfg.mode === 'junction' ? cfg.junction : null}
              suspects={alarmed ? result.alarm.suspects.slice(0, 3).map((s) => s.junction) : []}
              drops={now?.pressure_drop} loggers={result?.loggers}
              onPick={(p) => p.kind === 'node' && p.type === 'Junction' && set({ ...cfg, mode: 'junction', junction: p.id })} />
            <div className="legend"><span><i className="k-logger" />Pressure logger</span><span><i className="k-leak" />True leak</span><span><i className="k-suspect" />Model suspects</span><span><i className="k-drop" />Pressure drop</span><span><i className="k-valve" />Valve to close</span></div>
          </Card>
          <Card title="Why: unexplained inflow per zone" aside={<span className="muted">darker = more water than demand explains</span>}>
            {result ? <Evidence timeline={result.timeline} upto={step} zone={alarmed ? result.alarm.zone : null} /> : <p className="empty">Run a day to see the water balance build up.</p>}
          </Card>
        </div>

        <div className="stack">
          <section className={`card verdict ${alarmed ? 'bad' : result ? 'good' : ''}`} aria-live="polite">
            <span className="verdict-icon"><Icon name={alarmed ? 'alert' : result ? 'check' : 'pulse'} size={26} /></span>
            {!result && <div><h3>Ready</h3><p>Choose a scenario and run the day.</p></div>}
            {result && !alarmed && <div><h3>{now.flagged ? 'Abnormal reading, confirming' : 'No alarm'}</h3><p>Leak probability {conf(now.probability)} at {hhmm(now.hour)}</p></div>}
            {alarmed && <div><h3>Leak in zone {result.alarm.zone + 1} <Priority level={result.alarm.priority} /></h3>
              <p>Confirmed {hhmm(result.alarm.hour)} · zone confidence {conf(result.alarm.confidence)}{result.alarm.flow_lps != null && ` · about ${num(result.alarm.flow_lps)} L/s`}</p></div>}
          </section>
          <Card title="Leak probability">
            {result ? <LineChart width={420} height={220} labels={result.timeline.map((x) => `${x.hour}h`)} upto={step} threshold={result.threshold} format={(v) => pct(v, 0)}
              series={[{ name: 'Model', color: 'var(--accent)', values: result.timeline.map((x) => x.probability), area: true },
                { name: 'Truth', color: 'var(--bad)', values: result.timeline.map((x) => (x.leaking ? 1 : 0)), dash: '5 5' }]} />
              : <p className="empty">The line fills in as the day plays.</p>}
          </Card>
          <Card title="Most likely junctions">
            {alarmed ? <ol className="suspects">{result.alarm.suspects.map((s) => <li key={s.junction}><span>Junction {s.junction}</span><span className="bar-track"><span className="bar-fill" style={{ width: pct(s.confidence) }} /></span><b>{conf(s.confidence)}</b></li>)}</ol>
              : <p className="empty">Ranked once an alarm is confirmed.</p>}
          </Card>
        </div>
      </div>

      {done && result.alarm && <Card title="Isolation options"
        aside={result.incident_id ? <Link className="btn primary" to={`/app/incidents/${result.incident_id}`}>Open incident #{result.incident_id}<Icon name="arrow" /></Link>
          : <span className="muted">{user.role === 'viewer' ? 'Viewers can simulate but not raise incidents.' : ''}</span>}>
        <PlanCards plans={result.alarm.plans} noAction={result.no_action_litres} />
      </Card>}
      {done && <Card title="What really happened">
        <p>{result.truth.leak
          ? <>A leak of about {num(result.truth.flow_lps)} L/s began at {hhmm(result.truth.start_hour)} at junction {result.truth.leak} (zone {result.truth.zone + 1}). {result.alarm ? (result.alarm.zone === result.truth.zone ? 'The model picked the right zone.' : `The model picked zone ${result.alarm.zone + 1}, which is wrong.`) : 'The model missed it.'}</>
          : <>There was no leak. {result.alarm ? 'The model raised a false alarm.' : 'The model stayed quiet, as it should.'}</>}</p>
      </Card>}
    </>
  )
}

export function LiveNode() {
  const topo = useLoad('/topology')
  const history = useLoad('/live')
  const { user, toast } = useApp()
  const [running, setRunning] = useState(false)
  const [log, setLog] = useState([])
  const [cfg, set] = useState({ mode: 'random', seed: 4217 })
  const allowed = user.role !== 'viewer'

  useEffect(() => {
    if (!running) return
    if (log.length >= 11) { setRunning(false); history.reload(); return }
    let stale = false
    const id = setTimeout(async () => {
      try {
        const r = await api(`/live/demo?check=${log.length}`, { method: 'POST', body: cfg })
        if (stale) return
        setLog((l) => [...l, r])
        if (r.confirmed && !log.some((x) => x.confirmed)) toast(`Node reports a leak in zone ${r.zone + 1}`, 'bad')
      } catch (e) { toast(e.message, 'bad'); setRunning(false) }
    }, log.length ? 800 : 50)
    return () => { stale = true; clearTimeout(id) }
  }, [running, log, cfg, toast]) // eslint-disable-line react-hooks/exhaustive-deps

  const last = log[log.length - 1]
  const alarm = log.find((x) => x.confirmed)
  const stored = history.data?.reduce((n, x) => n + x.total, 0) ?? 0
  const begin = (mode) => { set({ mode, seed: Math.floor(Math.random() * 1e6) }); setLog([]); setRunning(true) }
  return (
    <>
      <PageHead title="Leak Lab" sub="A virtual field gateway sends one packet per check to the same API a real device would use.">
        <LabTabs />
        <button className="btn" disabled={!allowed || running} onClick={() => begin('none')}>Stream a normal day</button>
        <button className="btn primary" disabled={!allowed || running} onClick={() => begin('random')}><Icon name="play" />Stream a leak day</button>
        {running && <button className="btn" onClick={() => setRunning(false)}><Icon name="pause" />Stop</button>}
      </PageHead>
      {!allowed && <div className="note">Viewers can watch but not start the virtual node.</div>}
      <Kpis items={[
        { label: 'Node', value: running ? 'Streaming' : log.length ? 'Idle' : 'Standby', tone: running ? 'good' : '', note: 'virtual-node-1 (simulated)' },
        { label: 'Packets this day', value: `${log.length} / 11`, note: 'one per 2-hour check' },
        { label: 'Leak probability', value: last ? conf(last.probability) : '—', tone: last?.flagged ? 'warn' : '', note: last ? `at ${hhmm(last.hour)}` : 'waiting' },
        { label: 'Alarm', value: alarm ? `Zone ${alarm.zone + 1}` : 'None', tone: alarm ? 'bad' : 'good', note: alarm ? `confirmed ${hhmm(alarm.hour)}` : 'two checks needed' },
        { label: 'Readings in database', value: stored, note: 'kept across restarts' },
      ]} />
      <div className="grid cockpit">
        <Card className="span-map" title="Network seen by the node">
          {topo.data ? <NetworkMap topo={topo.data} highlightZone={alarm ? alarm.zone : null} leak={alarm ? last.true_leak : null} show={{ zones: true, loggers: true, meters: true }} height="clamp(360px, 55vh, 640px)" /> : <Loading error={topo.error} />}
        </Card>
        <Card className="span-side queue-card" title="Packets" aside={<code>POST /api/ingest</code>}>
          <div className="queue packets">
            {[...log].reverse().map((p) => <pre key={p.check} className={p.confirmed ? 'bad' : p.flagged ? 'warn' : ''}>{`${hhmm(p.hour)}  p(leak)=${p.probability.toFixed(3)}${p.confirmed ? `  ALARM zone ${p.zone + 1}` : p.flagged ? '  watching' : ''}\npressure m  ${p.packet.pressures.join(' ')} …\nflow L/s    ${p.packet.flows_lps.join(' ')} …`}</pre>)}
            {!log.length && <p className="empty">Start a stream to see packets arrive. A negative flow means water moving against the pipe's drawing direction.</p>}
          </div>
        </Card>
      </div>
      <Card title="From virtual to real">
        <p className="muted">A field gateway would send the same JSON with its device key (Admin, settings). Replacing the virtual node needs pressure loggers, district meters, calibration against the utility's own network model and retraining on its data.</p>
      </Card>
    </>
  )
}
