import { useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { conf, api, Badge, hhmm, Icon, kl, Loading, Modal, PageHead, pct, Stat, useApp, useLoad, when } from '../lib.jsx'
import { NetworkMap } from '../viz.jsx'

export function PlanCards({ plans, noAction, chosen, onApprove }) {
  const names = { zone: 'Close the whole zone', pinpoint: 'Pinpoint: pipes at the top suspect' }
  return (
    <div className="plans">
      {plans.map((p) => (
        <article key={p.kind} className={`plan ${chosen === p.kind ? 'chosen' : ''}`}>
          <h4>{names[p.kind]}{chosen === p.kind && <span className="badge s-repaired">approved</span>}</h4>
          <dl>
            <div><dt>Valves to close</dt><dd>{p.valves.length}</dd></div>
            <div><dt>Junctions losing water</dt><dd className={p.cut_off_count > 10 ? 'warn' : ''}>{p.cut_off_count}</dd></div>
            <div><dt>Share of demand cut</dt><dd>{pct(p.demand_cut_share)}</dd></div>
            <div><dt>Water saved today</dt><dd className="good">{kl(p.saved_litres)}</dd></div>
          </dl>
          <p className="muted">Pipes: {p.valves.join(', ')}</p>
          <p className="muted">{p.contains_leak === false ? 'In this simulation the leak point stays connected to supply.' : p.method === 'no saving could be verified' ? 'No saving could be verified.' : 'Checked by re-simulating the day with these valves closed.'}</p>
          {onApprove && <button className="btn primary" onClick={() => onApprove(p.kind)}><Icon name="check" />Approve this plan</button>}
        </article>
      ))}
      <article className="plan none">
        <h4>Do nothing</h4>
        <dl><div><dt>Water lost by midnight</dt><dd className="bad">{kl(noAction)}</dd></div></dl>
        <p className="muted">The leak runs until someone notices it on the street.</p>
      </article>
    </div>
  )
}

const STATUSES = ['detected', 'approved', 'isolated', 'repaired', 'dismissed']

export function Incidents() {
  const { data, error, reload } = useLoad('/incidents')
  const { toast } = useApp()
  const go = useNavigate()
  const [params] = useSearchParams()
  const [status, setStatus] = useState('')
  const [zone, setZone] = useState(params.get('zone') ?? '')
  const [q, setQ] = useState('')
  const [sort, setSort] = useState(['created', -1])
  if (!data) return <Loading error={error} />
  const rows = data.filter((r) => (!status || r.status === status) && (zone === '' || r.zone === Number(zone))
    && `#${r.id} zone ${r.zone + 1} ${r.assignee} ${r.status}`.toLowerCase().includes(q.toLowerCase()))
    .sort((a, b) => (a[sort[0]] > b[sort[0]] ? 1 : -1) * sort[1])
  const head = (key, label) => <th><button onClick={() => setSort([key, sort[0] === key ? -sort[1] : -1])}>{label}{sort[0] === key ? (sort[1] > 0 ? ' ↑' : ' ↓') : ''}</button></th>
  const exportCsv = async () => {
    try {
      const res = await api('/incidents.csv', { raw: true })
      const a = document.createElement('a')
      a.href = URL.createObjectURL(await res.blob()); a.download = 'jalrakshak-incidents.csv'; a.click()
      URL.revokeObjectURL(a.href)
      toast('CSV downloaded')
    } catch (e) { toast(e.message, 'bad') }
  }
  return (
    <>
      <PageHead title="Incidents" sub="Every confirmed alarm, from detection to repair.">
        <button className="btn ghost" onClick={reload}><Icon name="refresh" />Refresh</button>
        <button className="btn primary" onClick={exportCsv}><Icon name="download" />Export CSV</button>
      </PageHead>
      <div className="stats five">
        {STATUSES.map((s) => <Stat key={s} label={s} active={status === s} tone={s === 'detected' ? 'warn' : s === 'repaired' ? 'good' : ''}
          value={data.filter((r) => r.status === s).length} note={status === s ? 'filtering, click to clear' : 'click to filter'} onClick={() => setStatus(status === s ? '' : s)} />)}
      </div>
      <section className="card">
        <div className="toolbar">
          <div className="input"><Icon name="search" /><input placeholder="Search number, zone, crew or status" value={q} onChange={(e) => setQ(e.target.value)} /></div>
          <select value={zone} onChange={(e) => setZone(e.target.value)} aria-label="Filter by zone"><option value="">All zones</option>{[...Array(10)].map((_, z) => <option key={z} value={z}>Zone {z + 1}</option>)}</select>
          {(q || zone !== '' || status) && <button className="btn ghost" onClick={() => { setQ(''); setZone(''); setStatus('') }}>Clear</button>}
          <span className="muted">{rows.length} shown</span>
        </div>
        <div className="table-wrap"><table>
          <thead><tr>{head('id', 'Incident')}{head('created', 'Raised')}{head('zone', 'Zone')}{head('confidence', 'Confidence')}{head('saved_litres', 'Water saved')}{head('affected', 'Cut off')}<th>Crew</th>{head('status', 'Status')}</tr></thead>
          <tbody>{rows.map((r) => (
            <tr key={r.id} className="click" onClick={() => go(`/app/incidents/${r.id}`)}>
              <td><Link to={`/app/incidents/${r.id}`}>#{r.id}</Link></td><td>{when(r.created)}</td><td>Zone {r.zone + 1}</td><td>{conf(r.confidence)}</td><td>{kl(r.saved_litres)}</td><td>{r.affected}</td><td>{r.assignee || '—'}</td><td><Badge status={r.status} /></td>
            </tr>))}</tbody>
        </table></div>
        {!rows.length && <p className="empty">No incident matches these filters.</p>}
      </section>
    </>
  )
}

const MESSAGE = {
  English: (z, j, v) => `JalRakshak work order: probable leak in Zone ${z}, check junction ${j} first. Close pipes ${v}. Confirm when done.`,
  'हिन्दी': (z, j, v) => `जलरक्षक कार्य आदेश: ज़ोन ${z} में रिसाव की संभावना है, पहले जंक्शन ${j} जाँचें। पाइप ${v} बंद करें। काम होने पर पुष्टि करें।`,
  'मराठी': (z, j, v) => `जलरक्षक कामाचा आदेश: विभाग ${z} मध्ये गळतीची शक्यता आहे, आधी जंक्शन ${j} तपासा. पाईप ${v} बंद करा. काम झाल्यावर कळवा.`,
}

export function IncidentDetail() {
  const { id } = useParams()
  const { data, error, reload } = useLoad(`/incidents/${id}`)
  const topo = useLoad('/topology')
  const { user, toast } = useApp()
  const go = useNavigate()
  const [note, setNote] = useState('')
  const [crew, setCrew] = useState('')
  const [msgLang, setMsgLang] = useState('English')
  const [confirm, setConfirm] = useState(false)
  if (!data) return <><Link to="/app/incidents" className="back"><Icon name="back" />Back to incidents</Link><Loading error={error} /></>
  const r = data, d = r.data, a = d.alarm
  const can = user.role !== 'viewer'
  const chosen = d.chosen_plan
  const plan = a.plans.find((p) => p.kind === (chosen || 'zone'))
  const message = MESSAGE[msgLang](r.zone + 1, a.suspects[0].junction, plan.valves.join(', '))

  const act = async (action, extra = {}, done) => {
    try {
      await api(`/incidents/${id}/action`, { method: 'POST', body: { action, ...extra } })
      toast(done); reload()
    } catch (e) { toast(e.message, 'bad') }
  }
  const remove = async () => {
    try { await api(`/incidents/${r.id}`, { method: 'DELETE' }); toast('Incident deleted'); go('/app/incidents') } catch (e) { toast(e.message, 'bad') }
  }
  const steps = ['detected', 'approved', 'isolated', 'repaired']
  const at = steps.indexOf(r.status)
  return (
    <>
      <Link to="/app/incidents" className="back"><Icon name="back" />Back to incidents</Link>
      <PageHead title={`Incident #${r.id} · Zone ${r.zone + 1}`} sub={`Raised ${when(r.created)} · detected at ${hhmm(r.detected_hour)} of the simulated day`}>
        <Badge status={r.status} />
        <button className="btn ghost" onClick={() => window.print()}><Icon name="print" />Print report</button>
        {user.role === 'admin' && <button className="btn danger" onClick={() => setConfirm(true)}><Icon name="trash" />Delete</button>}
      </PageHead>

      <section className="card stepper">
        {steps.map((s, i) => <div key={s} className={`step ${r.status !== 'dismissed' && i <= at ? 'done' : ''}`}><span>{i + 1}</span>{s}</div>)}
        <div className="step-actions">
          {can && r.status === 'approved' && <button className="btn primary" onClick={() => act('isolate', {}, 'Valves marked closed')}><Icon name="valve" />Valves are closed</button>}
          {can && r.status === 'isolated' && <button className="btn primary" onClick={() => act('repair', {}, 'Marked repaired')}><Icon name="check" />Leak repaired</button>}
          {can && ['detected', 'approved'].includes(r.status) && <button className="btn ghost" onClick={() => act('dismiss', {}, 'Alarm dismissed')}>Dismiss as false alarm</button>}
          {can && ['dismissed', 'repaired'].includes(r.status) && <button className="btn ghost" onClick={() => act('reopen', {}, 'Incident reopened')}>Reopen</button>}
          {can && r.status === 'detected' && <span className="muted">Approve a plan below.</span>}
        </div>
      </section>

      <div className="stats">
        <Stat label="Zone confidence" value={conf(a.confidence, 1)} note={a.zone_ranking[1] ? `next: zone ${a.zone_ranking[1].zone + 1} (${pct(a.zone_ranking[1].p, 0)})` : ''} />
        <Stat label="Check first" value={`Junction ${a.suspects[0].junction}`} note={`${conf(a.suspects[0].confidence)} within the zone`} />
        <Stat label="Water saved" tone="good" value={kl(r.saved_litres)} note={`of ${kl(d.no_action_litres)} at risk`} />
        <Stat label="Junctions cut off" tone={r.affected > 10 ? 'warn' : ''} value={r.affected} note={chosen ? `${chosen} plan` : 'zone plan, not yet approved'} />
      </div>

      <section className="card">
        <div className="card-head"><h3>Isolation plans</h3></div>
        <PlanCards plans={a.plans} noAction={d.no_action_litres} chosen={chosen} onApprove={can && r.status === 'detected' ? (k) => act('approve', { plan: k }, 'Plan approved') : null} />
      </section>

      <div className="grid two-one">
        <section className="card">
          <div className="card-head"><h3>Where to go</h3></div>
          {topo.data ? <NetworkMap topo={topo.data} highlightZone={r.zone} valves={plan.valves} suspects={a.suspects.slice(0, 3).map((s) => s.junction)} height={460} /> : <Loading error={topo.error} />}
        </section>
        <div className="stack">
          <section className="card">
            <div className="card-head"><h3>Crew message</h3><div className="seg">{Object.keys(MESSAGE).map((l) => <button key={l} className={msgLang === l ? 'on' : ''} onClick={() => setMsgLang(l)}>{l}</button>)}</div></div>
            <p className="message">{message}</p>
            <button className="btn ghost" onClick={() => navigator.clipboard.writeText(message).then(() => toast('Message copied'), () => toast('Copy was blocked by the browser', 'bad'))}><Icon name="copy" />Copy message</button>
          </section>
          {can && <section className="card">
            <div className="card-head"><h3>Crew and notes</h3><span className="muted">{r.assignee ? `Assigned: ${r.assignee}` : 'Unassigned'}</span></div>
            <form className="inline" onSubmit={(e) => { e.preventDefault(); act('assign', { text: crew }, 'Crew assigned'); setCrew('') }}>
              <select value={crew} onChange={(e) => setCrew(e.target.value)} aria-label="Crew"><option value="">Choose crew…</option><option>Crew A</option><option>Crew B</option><option>Crew C</option></select>
              <button className="btn ghost" disabled={!crew}>Assign</button>
            </form>
            <form className="inline" onSubmit={(e) => { e.preventDefault(); act('note', { text: note }, 'Note added'); setNote('') }}>
              <input value={note} maxLength={300} placeholder="Add a note from the field" onChange={(e) => setNote(e.target.value)} />
              <button className="btn ghost" disabled={!note.trim()}>Add</button>
            </form>
          </section>}
          <section className="card grow">
            <div className="card-head"><h3>History</h3></div>
            <ul className="feed">{r.events.map((e) => <li key={e.id}><span className="dot" /><span><b>{e.who}</b> {e.action}{e.detail && `: ${e.detail}`}<small>{when(e.ts)}</small></span></li>)}</ul>
          </section>
        </div>
      </div>
      {confirm && <Modal title={`Delete incident #${r.id}?`} onClose={() => setConfirm(false)}>
        <p>This removes the incident from the database. It cannot be undone.</p>
        <div className="modal-actions">
          <button className="btn ghost" onClick={() => setConfirm(false)}>Cancel</button>
          <button className="btn danger" onClick={remove}>Delete incident</button>
        </div>
      </Modal>}
    </>
  )
}
