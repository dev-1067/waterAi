import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Icon, Loading, PageHead, pct, Stat, useLoad, ZONE_COLORS } from '../lib.jsx'
import { NetworkMap } from '../viz.jsx'

export function NetworkPage() {
  const { data: topo, error } = useLoad('/topology')
  const [show, setShow] = useState({ zones: true, loggers: true, meters: false })
  const [pick, setPick] = useState(null)
  const [q, setQ] = useState('')
  const [zone, setZone] = useState(null)
  if (!topo) return <Loading error={error} />
  const junctions = topo.nodes.filter((n) => n.type === 'Junction')
  const find = (e) => {
    e.preventDefault()
    const node = topo.nodes.find((n) => n.id.toLowerCase() === q.trim().toLowerCase())
    setPick(node ? { kind: 'node', ...node } : { kind: 'none' })
  }
  const touching = pick?.kind === 'node' ? topo.links.filter((l) => l.from === pick.id || l.to === pick.id) : []
  return (
    <>
      <PageHead title="Network Map" sub={`EPANET Net3 benchmark: ${junctions.length} junctions, ${topo.links.length} pipes and pumps. Layout ${topo.layout}.`}>
        <form className="input" onSubmit={find}><Icon name="search" /><input placeholder="Find junction, e.g. 35" value={q} onChange={(e) => setQ(e.target.value)} /></form>
      </PageHead>
      <section className="card toolbar">
        {[['zones', 'Zone colours'], ['loggers', `Pressure loggers (${topo.loggers.length})`], ['meters', `Flow meters (${topo.meters.length})`]].map(([k, l]) => (
          <label key={k} className="toggle"><input type="checkbox" checked={show[k]} onChange={() => setShow({ ...show, [k]: !show[k] })} /><span />{l}</label>))}
        <select value={zone ?? ''} onChange={(e) => setZone(e.target.value === '' ? null : Number(e.target.value))} aria-label="Highlight zone"><option value="">Highlight a zone…</option>{topo.zones.map((z) => <option key={z.id} value={z.id}>Zone {z.id + 1}</option>)}</select>
      </section>
      <div className="grid two-one">
        <section className="card">
          <NetworkMap topo={topo} show={show} highlightZone={zone} height={620} selected={pick?.id} onPick={setPick} />
          <div className="legend"><span><i className="k-logger" />Logger</span><span><i className="k-meter" />Flow meter</span><span><i className="k-source" />Tank or reservoir</span><span className="muted">Drag to pan, use + and − to zoom</span></div>
        </section>
        <section className="card">
          {!pick && <><h3>Inspect</h3><p className="muted">Click a junction or a pipe on the map, or search by number.</p>
            <dl className="facts"><div><dt>Junctions</dt><dd>{junctions.length}</dd></div><div><dt>Tanks and reservoirs</dt><dd>{topo.nodes.length - junctions.length}</dd></div><div><dt>Pipes and pumps</dt><dd>{topo.links.length}</dd></div><div><dt>Zones</dt><dd>{topo.zones.length}</dd></div></dl></>}
          {pick?.kind === 'none' && <p className="empty">No node called “{q}”.</p>}
          {pick?.kind === 'node' && <>
            <h3>{pick.type} {pick.id}</h3>
            <dl className="facts">
              <div><dt>Zone</dt><dd>{pick.zone >= 0 ? pick.zone + 1 : 'Source'}</dd></div>
              <div><dt>Base demand</dt><dd>{pick.demand} L/s</dd></div>
              <div><dt>Pressure logger</dt><dd>{pick.sensor ? 'Fitted' : 'No'}</dd></div>
              <div><dt>Connected pipes</dt><dd>{touching.map((l) => l.id).join(', ')}</dd></div>
            </dl>
            {pick.type === 'Junction' && <Link className="btn primary" to={`/app/lab?junction=${encodeURIComponent(pick.id)}`}><Icon name="flask" />Simulate a leak here</Link>}
          </>}
          {pick?.kind === 'link' && <>
            <h3>{pick.type} {pick.id}</h3>
            <dl className="facts">
              <div><dt>From → to</dt><dd>{pick.from} → {pick.to}</dd></div>
              {pick.type === 'Pipe' && <><div><dt>Length</dt><dd>{pick.length.toLocaleString('en-IN')} m</dd></div><div><dt>Diameter</dt><dd>{pick.diameter_mm} mm</dd></div></>}
              <div><dt>Flow meter</dt><dd>{pick.meter ? 'Fitted' : 'No'}</dd></div>
            </dl>
          </>}
        </section>
      </div>
    </>
  )
}

export function Zones() {
  const topo = useLoad('/topology')
  const dash = useLoad('/dashboard')
  const go = useNavigate()
  const [sort, setSort] = useState('id')
  const [view, setView] = useState('cards')
  if (!topo.data || !dash.data) return <Loading error={topo.error || dash.error} />
  const zones = topo.data.zones.map((z) => ({ ...z, ...dash.data.by_zone[z.id], id: z.id }))
    .sort((a, b) => (sort === 'id' ? a.id - b.id : b[sort] - a[sort]))
  return (
    <>
      <PageHead title="Zones" sub="Ten isolation zones and what closing each one would cost.">
        <select value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort zones"><option value="id">Sort by number</option><option value="total">Most incidents</option><option value="demand_share">Highest demand</option><option value="cut_off">Most cut off</option></select>
        <div className="seg">{['cards', 'table'].map((v) => <button key={v} className={view === v ? 'on' : ''} onClick={() => setView(v)}>{v}</button>)}</div>
      </PageHead>
      <div className="stats">
        <Stat label="Zones" value={zones.length} />
        <Stat label="Pressure loggers" value={topo.data.loggers.length} note={`layout ${topo.data.layout}`} />
        <Stat label="Flow meters" value={topo.data.meters.length} />
        <Stat label="Zones with open incidents" value={zones.filter((z) => z.open).length} tone={zones.some((z) => z.open) ? 'warn' : 'good'} />
      </div>
      {view === 'cards' ? <div className="zone-grid">
        {zones.map((z) => (
          <article key={z.id} className="card zone" style={{ '--zone': ZONE_COLORS[z.id] }}>
            <h3>Zone {z.id + 1}{z.open > 0 && <span className="badge s-detected">{z.open} open</span>}</h3>
            <dl className="facts">
              <div><dt>Junctions</dt><dd>{z.junctions}</dd></div><div><dt>Demand share</dt><dd>{pct(z.demand_share)}</dd></div>
              <div><dt>Loggers</dt><dd>{z.loggers.join(', ')}</dd></div><div><dt>Boundary valves</dt><dd>{z.valves.length}</dd></div>
              <div><dt>Cut off if isolated</dt><dd>{z.cut_off}</dd></div><div><dt>Incidents</dt><dd>{z.total}</dd></div>
            </dl>
            <button className="btn ghost wide" onClick={() => go(`/app/incidents?zone=${z.id}`)}>See incidents</button>
          </article>))}
      </div> : <section className="card"><div className="table-wrap"><table>
        <thead><tr><th>Zone</th><th>Junctions</th><th>Demand share</th><th>Loggers</th><th>Valves</th><th>Cut off if isolated</th><th>Incidents</th><th>Open</th></tr></thead>
        <tbody>{zones.map((z) => <tr key={z.id}><td><span className="dot" style={{ background: ZONE_COLORS[z.id] }} /> Zone {z.id + 1}</td><td>{z.junctions}</td><td>{pct(z.demand_share)}</td><td>{z.loggers.join(', ')}</td><td>{z.valves.length}</td><td>{z.cut_off}</td><td>{z.total}</td><td>{z.open}</td></tr>)}</tbody>
      </table></div></section>}
    </>
  )
}
