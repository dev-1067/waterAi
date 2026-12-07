import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Card, Icon, Kpis, Loading, PageHead, pct, Seg, Tabs, useLoad, ZONE_COLORS } from '../lib.jsx'
import { NetworkMap } from '../viz.jsx'

const NetTabs = () => <Tabs items={[['/app/network', 'Map', true], ['/app/network/zones', 'Zones'], ['/app/network/risk', 'Pipe risk']]} />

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
      <PageHead title="Network" sub={`EPANET Net3 benchmark: ${junctions.length} junctions, ${topo.links.length} pipes and pumps. Sensor layout ${topo.layout}.`}>
        <NetTabs />
        <form className="input" onSubmit={find}><Icon name="search" /><input aria-label="Find junction" placeholder="Find junction, e.g. 35" value={q} onChange={(e) => setQ(e.target.value)} /></form>
      </PageHead>
      <div className="grid cockpit">
        <Card className="span-map" title="Network map" aside={<div className="toolbar tight">
          {[['zones', 'Zone colours'], ['loggers', `Loggers (${topo.loggers.length})`], ['meters', `Flow meters (${topo.meters.length})`]].map(([k, l]) => (
            <label key={k} className="toggle"><input type="checkbox" checked={show[k]} onChange={() => setShow({ ...show, [k]: !show[k] })} /><span />{l}</label>))}
          <select value={zone ?? ''} onChange={(e) => setZone(e.target.value === '' ? null : Number(e.target.value))} aria-label="Highlight zone"><option value="">Highlight a zone…</option>{topo.zones.map((z) => <option key={z.id} value={z.id}>Zone {z.id + 1}</option>)}</select>
        </div>}>
          <NetworkMap topo={topo} show={show} highlightZone={zone} height="clamp(420px, 66vh, 760px)" selected={pick?.id} onPick={setPick} />
          <div className="legend"><span><i className="k-logger" />Logger</span><span><i className="k-meter" />Flow meter</span><span><i className="k-source" />Tank or reservoir</span><span className="muted">Drag to pan, use + and − to zoom</span></div>
        </Card>
        <Card className="span-side" title={!pick || pick.kind === 'none' ? 'Inspect' : `${pick.type} ${pick.id}`}>
          {!pick && <><p className="muted">Click a junction or a pipe on the map, or search by number.</p>
            <dl className="facts"><div><dt>Junctions</dt><dd>{junctions.length}</dd></div><div><dt>Tanks and reservoirs</dt><dd>{topo.nodes.length - junctions.length}</dd></div><div><dt>Pipes and pumps</dt><dd>{topo.links.length}</dd></div><div><dt>Zones</dt><dd>{topo.zones.length}</dd></div></dl></>}
          {pick?.kind === 'none' && <p className="empty">No node called “{q}”.</p>}
          {pick?.kind === 'node' && <>
            <dl className="facts">
              <div><dt>Zone</dt><dd>{pick.zone >= 0 ? pick.zone + 1 : 'Source'}</dd></div>
              <div><dt>Base demand</dt><dd>{pick.demand} L/s</dd></div>
              <div><dt>Pressure logger</dt><dd>{pick.sensor ? 'Fitted' : 'No'}</dd></div>
              <div><dt>Connected pipes</dt><dd>{touching.map((l) => l.id).join(', ')}</dd></div>
            </dl>
            {pick.type === 'Junction' && <Link className="btn primary" to={`/app/lab?junction=${encodeURIComponent(pick.id)}`}><Icon name="flask" />Simulate a leak here</Link>}
          </>}
          {pick?.kind === 'link' && <dl className="facts">
            <div><dt>From → to</dt><dd>{pick.from} → {pick.to}</dd></div>
            {pick.type === 'Pipe' && <><div><dt>Length</dt><dd>{pick.length.toLocaleString('en-IN')} m</dd></div><div><dt>Diameter</dt><dd>{pick.diameter_mm} mm</dd></div></>}
            <div><dt>Flow meter</dt><dd>{pick.meter ? 'Fitted' : 'No'}</dd></div>
          </dl>}
        </Card>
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
      <PageHead title="Network" sub="Ten isolation zones and what closing each one would cost.">
        <NetTabs />
        <select value={sort} onChange={(e) => setSort(e.target.value)} aria-label="Sort zones"><option value="id">Sort by number</option><option value="total">Most incidents</option><option value="demand_share">Highest demand</option><option value="cut_off">Most cut off</option></select>
        <Seg label="View" value={view} onChange={setView} options={[['cards', 'Cards'], ['table', 'Table']]} />
      </PageHead>
      {view === 'cards' ? <div className="zone-grid">
        {zones.map((z) => (
          <article key={z.id} className="card zone" style={{ '--zone': ZONE_COLORS[z.id] }}>
            <h3><i />Zone {z.id + 1}{z.open > 0 && <span className="badge s-detected">{z.open} open</span>}</h3>
            <dl className="facts">
              <div><dt>Junctions</dt><dd>{z.junctions}</dd></div><div><dt>Demand share</dt><dd>{pct(z.demand_share)}</dd></div>
              <div><dt>Loggers</dt><dd>{z.loggers.join(', ')}</dd></div><div><dt>Boundary valves</dt><dd>{z.valves.length}</dd></div>
              <div><dt>Cut off if isolated</dt><dd>{z.cut_off}</dd></div><div><dt>Incidents</dt><dd>{z.total}</dd></div>
              <div><dt>Resident reports</dt><dd>{z.reports}</dd></div>
            </dl>
            <button className="btn wide" onClick={() => go(`/app/incidents?zone=${z.id}`)}>See incidents</button>
          </article>))}
      </div> : <Card><div className="table-wrap"><table>
        <thead><tr><th>Zone</th><th>Junctions</th><th>Demand share</th><th>Loggers</th><th>Valves</th><th>Cut off if isolated</th><th>Incidents</th><th>Open</th><th>Reports</th></tr></thead>
        <tbody>{zones.map((z) => <tr key={z.id}><td><span className="dot" style={{ background: ZONE_COLORS[z.id] }} /> Zone {z.id + 1}</td><td>{z.junctions}</td><td>{pct(z.demand_share)}</td><td>{z.loggers.join(', ')}</td><td>{z.valves.length}</td><td>{z.cut_off}</td><td>{z.total}</td><td>{z.open}</td><td>{z.reports}</td></tr>)}</tbody>
      </table></div></Card>}
    </>
  )
}

export function Risk() {
  const topo = useLoad('/topology')
  const crit = useLoad('/criticality')
  const [pick, setPick] = useState(null)
  if (!topo.data || !crit.data) return <Loading error={topo.error || crit.error} />
  const rows = crit.data
  const risk = Object.fromEntries(rows.map((r) => [r.id, r.demand_share || (r.cut_off ? 0.001 : 0)]))
  const risky = rows.filter((r) => r.cut_off > 0)
  const selected = rows.find((r) => r.id === pick)
  return (
    <>
      <PageHead title="Network" sub="If this pipe has to be shut, who loses water? Use it to decide where to add valves, spares or a second feed.">
        <NetTabs />
      </PageHead>
      <Kpis items={[
        { label: 'Pipes and pumps checked', value: rows.length, note: 'each one closed on its own' },
        { label: 'Single points of failure', tone: 'warn', value: risky.length, note: 'closing it cuts someone off' },
        { label: 'Worst single pipe', tone: 'bad', value: pct(rows[0].demand_share), note: `of demand, link ${rows[0].id}` },
        { label: 'Backed up by another route', tone: 'good', value: rows.length - risky.length, note: 'no junction cut off' },
      ]} />
      <div className="grid two-one">
        <Card title="Risk map" aside={<div className="legend inline-legend"><span><i className="k-valve" />over 5% of demand</span><span><i className="k-meter" />some cut off</span></div>}>
          <NetworkMap topo={topo.data} risk={risk} selected={pick} show={{ zones: false }} height="clamp(420px, 60vh, 700px)" onPick={(p) => p.kind === 'link' && setPick(p.id)} />
          {selected && <p className="message">Link {selected.id} ({selected.diameter_mm} mm, {selected.length.toLocaleString('en-IN')} m): shutting it cuts off <b>{selected.cut_off}</b> junctions and <b>{pct(selected.demand_share)}</b> of demand.</p>}
        </Card>
        <Card title="Most critical first">
          <div className="table-wrap scroll"><table>
            <thead><tr><th>Link</th><th>Zone</th><th>Cut off</th><th>Demand lost</th></tr></thead>
            <tbody>{risky.map((r) => <tr key={r.id} className={`click ${pick === r.id ? 'highlight' : ''}`} onClick={() => setPick(r.id)}><td><b>{r.id}</b> <span className="muted">{r.type}</span></td><td>{r.zone + 1}</td><td>{r.cut_off}</td><td>{pct(r.demand_share)}</td></tr>)}</tbody>
          </table></div>
        </Card>
      </div>
    </>
  )
}
