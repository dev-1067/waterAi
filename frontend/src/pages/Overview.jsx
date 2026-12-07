import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ago, api, Badge, Card, conf, CountUp, Icon, KINDS, kl, Kpis, Loading, num, PageHead, Priority, Sample, useApp, useLoad, ZONE_COLORS } from '../lib.jsx'
import { Columns, NetworkMap } from '../viz.jsx'

export default function Overview() {
  const { data, error, reload } = useLoad('/dashboard', 10000)
  const topo = useLoad('/topology')
  const status = useLoad('/public/status', 10000)
  const { user, toast } = useApp()
  const go = useNavigate()
  const [zone, setZone] = useState(null)
  if (!data) return <Loading error={error} />
  const can = user.role !== 'viewer'
  const first = data.queue[0]
  const shown = zone ?? first?.zone ?? null
  const approve = async (r) => {
    try {
      await api(`/incidents/${r.id}/action`, { method: 'POST', body: { action: 'approve', plan: 'zone' } })
      toast(`Zone plan approved for #${r.id}`); reload(); status.reload()
    } catch (e) { toast(e.message, 'bad') }
  }
  const pins = data.reports.map((r) => ({ junction: r.junction, tone: r.status === 'linked' ? 'linked' : 'new', title: `${KINDS[r.kind]} reported by a resident` }))
  return (
    <>
      <PageHead title="Overview" sub={`${user.name.split(' ')[0]}, this is the network now. Figures refresh every 10 seconds.`}>
        {data.sample_count > 0 && <span className="note-inline">History includes {data.sample_count} sample incidents</span>}
        <button className="btn" onClick={() => { reload(); status.reload() }}><Icon name="refresh" />Refresh</button>
        <Link className="btn primary" to="/app/lab"><Icon name="play" />Run a leak drill</Link>
      </PageHead>

      <Kpis items={[
        { label: 'Open incidents', tone: data.waiting ? 'bad' : 'good', value: <CountUp value={data.open} />, note: `${data.waiting} waiting for a decision`, onClick: () => go('/app/incidents') },
        { label: 'Water escaping now', tone: data.leaking_lps ? 'warn' : '', value: <CountUp value={data.leaking_lps} suffix=" L/s" />, note: 'estimated from zone water balance', onClick: () => go('/app/incidents/board') },
        { label: 'Water saved', tone: 'accent', value: <CountUp value={data.saved_kl} suffix=" kL" />, note: 'checked by re-simulating each plan', onClick: () => go('/app/insights'), spark: data.days.map((d) => d.saved_kl) },
        { label: 'Value of that water', value: <CountUp value={data.saved_rupees / 1e5} digits={1} prefix="₹" suffix=" lakh" />, note: 'at the tariff set in Admin', onClick: () => go('/app/insights') },
        { label: 'Daily needs covered', value: <CountUp value={data.person_days} />, note: 'person-days at 135 L each', onClick: () => go('/app/insights') },
        { label: 'Incidents repaired', value: <CountUp value={data.repaired} />, note: `of ${data.total} logged`, onClick: () => go('/app/incidents') },
      ]} />

      <div className="grid cockpit">
        <Card className="span-map" title="Live network"
              aside={<div className="chips">{data.by_zone.map((z) => (
                <button key={z.zone} className={`chip ${shown === z.zone ? 'on' : ''}`} onClick={() => setZone(zone === z.zone ? null : z.zone)} aria-label={`Zone ${z.zone + 1}`}>
                  <i style={{ background: ZONE_COLORS[z.zone] }} />{z.zone + 1}{z.open > 0 && <b>{z.open}</b>}
                </button>))}</div>}>
          {topo.data ? <NetworkMap topo={topo.data} highlightZone={shown} dry={status.data?.junctions} pins={pins} height="clamp(360px, 52vh, 640px)" /> : <Loading error={topo.error} />}
          <div className="legend"><span><i className="k-logger" />Pressure logger</span><span><i className="k-leak" />Supply off or due</span><span><i className="k-pin" />Resident report</span><span><i className="k-source" />Tank or reservoir</span></div>
        </Card>

        <Card className="span-side queue-card" title="Action queue" aside={<Link to="/app/incidents/board">Dispatch board</Link>}>
          <div className="queue">
            {data.queue.map((r) => (
              <article key={r.id} className={`ticket ${r.status}`} onMouseEnter={() => setZone(r.zone)}>
                <div className="ticket-top"><Priority level={r.priority} /><Link to={`/app/incidents/${r.id}`}>Zone {r.zone + 1} · #{r.id}</Link><Badge status={r.status} /></div>
                <p>{r.flow_lps ? <><b>{num(r.flow_lps)} L/s</b> estimated · </> : ''}{conf(r.confidence)} sure of zone · {ago(r.created)} <Sample on={r.sample} /></p>
                <div className="ticket-actions">
                  <span className="muted">{r.assignee || 'No crew yet'} · {kl(r.saved_litres)} saveable</span>
                  {can && r.status === 'detected' && <button className="btn sm primary" onClick={() => approve(r)}>Approve</button>}
                  <Link className="btn sm" to={`/app/incidents/${r.id}`}>Open</Link>
                </div>
              </article>
            ))}
            {!data.queue.length && <p className="empty">Nothing open. Run a leak drill to raise an alarm.</p>}
          </div>
        </Card>
      </div>

      <div className="grid thirds">
        <Card title="Water saved, last 14 days" aside={<span className="muted">kL per day</span>}>
          <Columns height={150} items={data.days.map((d) => ({ label: d.date.slice(0, 2), value: d.saved_kl }))} />
          <div className="table-wrap tight"><table>
            <thead><tr><th>Crew</th><th>Open jobs</th><th>Duty</th></tr></thead>
            <tbody>{data.crews.map((c) => <tr key={c.id}><td><Icon name="truck" size={14} /> {c.name}</td><td>{c.open_jobs}</td><td><span className={`dot ${c.on_duty ? 'green' : ''}`} /> {c.on_duty ? 'on' : 'off'}</td></tr>)}</tbody>
          </table></div>
        </Card>
        <Card title="What residents report" aside={<Link to="/app/reports">All reports</Link>}>
          <ul className="feed">
            {data.reports.map((r) => (
              <li key={r.id}><span className={`dot ${r.status === 'linked' ? 'blue' : 'amber'}`} />
                <span><b>{KINDS[r.kind]}</b> near junction {r.junction}, zone {r.zone + 1} <Sample on={r.sample} />
                  <small>{r.status === 'linked' ? <>matches <Link to={`/app/incidents/${r.incident_id}`}>alarm #{r.incident_id}</Link></> : 'no sensor alarm explains this yet'} · {ago(r.created)}</small></span></li>
            ))}
          </ul>
          {!data.reports.length && <p className="empty">No open reports.</p>}
        </Card>
        <Card title="Activity" aside={<Link to="/app/admin/activity">Full log</Link>}>
          <ul className="feed">
            {data.events.slice(0, 7).map((e) => <li key={e.id}><span className="dot" /><span><b>{e.who}</b> {e.action}{e.incident_id ? <> · <Link to={`/app/incidents/${e.incident_id}`}>#{e.incident_id}</Link></> : ''}<small>{ago(e.ts)}</small></span></li>)}
          </ul>
        </Card>
      </div>
    </>
  )
}
