import { useState } from 'react'
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ago, api, Badge, Card, conf, download, hhmm, Icon, KINDS, kl, Kpis, Loading, Modal, num, PageHead, pct, Priority, Sample, Seg, Tabs, useApp, useLoad, when } from '../lib.jsx'
import { Evidence, NetworkMap } from '../viz.jsx'

export function PlanCards({ plans, noAction, chosen, onApprove }) {
  const names = { zone: 'Close the whole zone', pinpoint: 'Pinpoint: pipes at the top suspect' }
  return (
    <div className="plans">
      {plans.map((p) => (
        <article key={p.kind} className={`plan ${chosen === p.kind ? 'chosen' : ''}`}>
          <h4>{names[p.kind]}{chosen === p.kind && <span className="badge s-repaired">approved</span>}</h4>
          <p className="plan-big"><b>{kl(p.saved_litres)}</b> saved today</p>
          <dl>
            <div><dt>Valves to close</dt><dd>{p.valves.length}</dd></div>
            <div><dt>Junctions losing water</dt><dd className={p.cut_off_count > 10 ? 'warn' : ''}>{p.cut_off_count}</dd></div>
            <div><dt>Share of demand cut</dt><dd>{pct(p.demand_cut_share)}</dd></div>
          </dl>
          <p className="muted">Pipes: {p.valves.join(', ')}</p>
          <p className="muted">{p.contains_leak === false ? 'In this simulation the leak point stays connected to supply.' : p.method === 'no saving could be verified' ? 'No saving could be verified.' : 'Checked by re-simulating the day with these valves closed.'}</p>
          {onApprove && <button className="btn primary" onClick={() => onApprove(p.kind)}><Icon name="check" />Approve this plan</button>}
        </article>
      ))}
      <article className="plan none">
        <h4>Do nothing</h4>
        <p className="plan-big bad"><b>{kl(noAction)}</b> lost by midnight</p>
        <p className="muted">The leak runs until someone notices it on the street.</p>
      </article>
    </div>
  )
}

const STATUSES = ['detected', 'approved', 'isolated', 'repaired', 'dismissed']
const IncidentTabs = () => <Tabs items={[['/app/incidents', 'List', true], ['/app/incidents/board', 'Dispatch board']]} />

export function Incidents() {
  const { data, error, reload } = useLoad('/incidents', 15000)
  const { toast } = useApp()
  const go = useNavigate()
  const [params] = useSearchParams()
  const [status, setStatus] = useState('')
  const [zone, setZone] = useState(params.get('zone') ?? '')
  const [q, setQ] = useState('')
  const [sort, setSort] = useState(['created', -1])
  if (!data) return <Loading error={error} />
  const rows = data.filter((r) => (!status || r.status === status) && (zone === '' || r.zone === Number(zone))
    && `#${r.id} zone ${r.zone + 1} ${r.assignee} ${r.status} ${r.priority}`.toLowerCase().includes(q.toLowerCase()))
    .sort((a, b) => (a[sort[0]] > b[sort[0]] ? 1 : -1) * sort[1])
  const head = (key, label) => <th aria-sort={sort[0] === key ? (sort[1] > 0 ? 'ascending' : 'descending') : undefined}><button onClick={() => setSort([key, sort[0] === key ? -sort[1] : -1])}>{label}{sort[0] === key ? (sort[1] > 0 ? ' ↑' : ' ↓') : ''}</button></th>
  const exportCsv = () => download('/incidents.csv', 'jalrakshak-incidents.csv').then(() => toast('CSV downloaded'), (e) => toast(e.message, 'bad'))
  return (
    <>
      <PageHead title="Incidents" sub="Every confirmed alarm, from detection to repair.">
        <IncidentTabs />
        <button className="btn" onClick={reload}><Icon name="refresh" />Refresh</button>
        <button className="btn primary" onClick={exportCsv}><Icon name="download" />Export CSV</button>
      </PageHead>
      <Kpis items={STATUSES.map((s) => ({
        label: s, active: status === s, tone: s === 'detected' ? 'bad' : s === 'repaired' ? 'good' : '',
        value: data.filter((r) => r.status === s).length, note: status === s ? 'filtering, click to clear' : 'click to filter', onClick: () => setStatus(status === s ? '' : s),
      }))} />
      <Card>
        <div className="toolbar">
          <div className="input"><Icon name="search" /><input aria-label="Search incidents" placeholder="Search number, zone, crew or status" value={q} onChange={(e) => setQ(e.target.value)} /></div>
          <select value={zone} onChange={(e) => setZone(e.target.value)} aria-label="Filter by zone"><option value="">All zones</option>{[...Array(10)].map((_, z) => <option key={z} value={z}>Zone {z + 1}</option>)}</select>
          {(q || zone !== '' || status) && <button className="btn" onClick={() => { setQ(''); setZone(''); setStatus('') }}>Clear</button>}
          <span className="muted">{rows.length} shown</span>
        </div>
        <div className="table-wrap"><table>
          <thead><tr>{head('id', 'Incident')}{head('priority', 'Priority')}{head('created', 'Raised')}{head('zone', 'Zone')}{head('confidence', 'Confidence')}{head('flow_lps', 'Est. leak')}{head('saved_litres', 'Water saved')}{head('affected', 'Cut off')}{head('report_count', 'Reports')}<th>Crew</th>{head('status', 'Status')}</tr></thead>
          <tbody>{rows.map((r) => (
            <tr key={r.id} className="click" onClick={() => go(`/app/incidents/${r.id}`)}>
              <td><Link to={`/app/incidents/${r.id}`}>#{r.id}</Link> <Sample on={r.sample} /></td><td><Priority level={r.priority} /></td><td>{when(r.created)}</td><td>Zone {r.zone + 1}</td><td>{conf(r.confidence)}</td>
              <td>{r.flow_lps ? `${num(r.flow_lps)} L/s` : '—'}</td><td>{kl(r.saved_litres)}</td><td>{r.affected}</td><td>{r.report_count || '—'}</td><td>{r.assignee || '—'}</td><td><Badge status={r.status} /></td>
            </tr>))}</tbody>
        </table></div>
        {!rows.length && <p className="empty">No incident matches these filters.</p>}
      </Card>
    </>
  )
}

const COLUMNS = [['detected', 'Needs approval', 'approve', 'Approve zone plan'], ['approved', 'Close the valves', 'isolate', 'Valves are closed'],
  ['isolated', 'Repair under way', 'repair', 'Leak repaired'], ['repaired', 'Repaired', null, null]]

export function Board() {
  const { data, error, reload } = useLoad('/incidents', 10000)
  const crews = useLoad('/crews', 10000)
  const { user, toast } = useApp()
  const [over, setOver] = useState(null)
  if (!data || !crews.data) return <Loading error={error || crews.error} />
  const can = user.role !== 'viewer'
  const send = async (id, body, ok) => {
    try { await api(`/incidents/${id}/action`, { method: 'POST', body }); toast(ok); reload(); crews.reload() } catch (e) { toast(e.message, 'bad') }
  }
  const drop = (e, status) => {
    e.preventDefault(); setOver(null)
    const r = data.find((x) => x.id === Number(e.dataTransfer.getData('id')))
    if (!r || r.status === status) return
    const next = COLUMNS.find((c) => c[0] === r.status)
    const target = COLUMNS[COLUMNS.indexOf(next) + 1]
    if (!target || target[0] !== status) return toast('Incidents move one step at a time', 'bad')
    send(r.id, { action: next[2], plan: next[2] === 'approve' ? 'zone' : null }, `#${r.id} moved to ${target[1].toLowerCase()}`)
  }
  const duty = async (c) => {
    try { await api(`/crews/${c.id}`, { method: 'PATCH', body: { on_duty: !c.on_duty } }); toast(`${c.name} is ${c.on_duty ? 'off' : 'on'} duty`); crews.reload() } catch (e) { toast(e.message, 'bad') }
  }
  return (
    <>
      <PageHead title="Incidents" sub="Drag a card one column to the right, or use its button. Assign the crew on the card.">
        <IncidentTabs />
      </PageHead>
      <div className="crew-strip">
        {crews.data.map((c) => (
          <div key={c.id} className={`crew ${c.on_duty ? '' : 'off'}`}>
            <Icon name="truck" /><div><b>{c.name}</b><small>Based in zone {c.base_zone + 1} · {c.open_jobs} open job{c.open_jobs === 1 ? '' : 's'}</small></div>
            <label className="toggle" title="On duty"><input type="checkbox" aria-label={`${c.name} on duty`} checked={!!c.on_duty} disabled={!can} onChange={() => duty(c)} /><span /></label>
          </div>
        ))}
      </div>
      <div className="board">
        {COLUMNS.map(([status, title, action, button]) => {
          const cards = data.filter((r) => r.status === status).sort((a, b) => a.priority.localeCompare(b.priority) || b.created - a.created)
          return (
            <section key={status} data-column={status} className={`column-board ${over === status ? 'over' : ''}`}
                     onDragOver={(e) => { e.preventDefault(); setOver(status) }} onDragLeave={() => setOver(null)} onDrop={(e) => drop(e, status)}>
              <h3>{title}<span>{cards.length}</span></h3>
              <div className="column-cards">
                {cards.slice(0, 12).map((r) => (
                  <article key={r.id} className="ticket" draggable={can && !!action} onDragStart={(e) => e.dataTransfer.setData('id', r.id)}>
                    <div className="ticket-top"><Priority level={r.priority} /><Link to={`/app/incidents/${r.id}`}>Zone {r.zone + 1} · #{r.id}</Link><Sample on={r.sample} /></div>
                    <p>{r.flow_lps ? <><b>{num(r.flow_lps)} L/s</b> · </> : ''}{kl(r.saved_litres)} saveable · {r.affected} cut off<br /><span className="muted">{ago(r.created)}{r.report_count ? ` · ${r.report_count} resident report${r.report_count > 1 ? 's' : ''}` : ''}</span></p>
                    {status !== 'repaired' && <select aria-label={`Crew for incident ${r.id}`} value={r.assignee} disabled={!can} onChange={(e) => e.target.value && send(r.id, { action: 'assign', text: e.target.value }, `${e.target.value} assigned to #${r.id}`)}>
                      <option value="">Assign crew…</option>{crews.data.map((c) => <option key={c.id} value={c.name} disabled={!c.on_duty}>{c.name}{c.on_duty ? '' : ' (off duty)'}</option>)}</select>}
                    {can && action && <button className="btn sm primary wide" onClick={() => send(r.id, { action, plan: action === 'approve' ? 'zone' : null }, `#${r.id}: ${button.toLowerCase()}`)}>{button}</button>}
                  </article>
                ))}
                {cards.length > 12 && <p className="muted pad">{cards.length - 12} more in the list.</p>}
                {!cards.length && <p className="empty">Empty</p>}
              </div>
            </section>
          )
        })}
      </div>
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
  const [msgLang, setMsgLang] = useState('English')
  const [confirm, setConfirm] = useState(false)
  if (!data) return <><Link to="/app/incidents" className="back"><Icon name="back" />Back to incidents</Link><Loading error={error} /></>
  const r = data, d = r.data, a = d.alarm
  const can = user.role !== 'viewer'
  const chosen = d.chosen_plan
  const plan = a.plans.find((p) => p.kind === (chosen || 'zone'))
  const message = MESSAGE[msgLang](r.zone + 1, a.suspects[0].junction, plan.valves.join(', '))
  const suggested = r.crew_order.find((c) => c.on_duty)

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
        <Sample on={r.sample} /><Priority level={r.priority} /><Badge status={r.status} />
        <button className="btn" onClick={() => window.print()}><Icon name="print" />Print report</button>
        {user.role === 'admin' && <button className="btn danger" onClick={() => setConfirm(true)}><Icon name="trash" />Delete</button>}
      </PageHead>

      <section className="card stepper">
        {steps.map((s, i) => <div key={s} className={`step ${r.status !== 'dismissed' && i <= at ? 'done' : ''}`}><span>{i + 1}</span>{s}</div>)}
        <div className="step-actions">
          {can && r.status === 'approved' && <button className="btn primary" onClick={() => act('isolate', {}, 'Valves marked closed')}><Icon name="valve" />Valves are closed</button>}
          {can && r.status === 'isolated' && <button className="btn primary" onClick={() => act('repair', {}, 'Marked repaired')}><Icon name="check" />Leak repaired</button>}
          {can && ['detected', 'approved'].includes(r.status) && <button className="btn" onClick={() => act('dismiss', {}, 'Alarm dismissed')}>Dismiss as false alarm</button>}
          {can && ['dismissed', 'repaired'].includes(r.status) && <button className="btn" onClick={() => act('reopen', {}, 'Incident reopened')}>Reopen</button>}
          {can && r.status === 'detected' && <span className="muted">Approve a plan below.</span>}
        </div>
      </section>

      <Kpis items={[
        { label: 'Zone confidence', value: conf(a.confidence, 1), note: a.zone_ranking[1] ? `next: zone ${a.zone_ranking[1].zone + 1} (${pct(a.zone_ranking[1].p, 0)})` : '' },
        { label: 'Estimated leak', value: r.flow_lps ? `${num(r.flow_lps)} L/s` : '—', note: 'extra inflow into the zone' },
        { label: 'Check first', value: `Junction ${a.suspects[0].junction}`, note: `${conf(a.suspects[0].confidence)} within the zone` },
        { label: 'Water saved', tone: 'good', value: kl(r.saved_litres), note: `of ${kl(d.no_action_litres)} at risk` },
        { label: 'Junctions cut off', tone: r.affected > 10 ? 'warn' : '', value: r.affected, note: chosen ? `${chosen} plan` : 'zone plan, not yet approved' },
      ]} />

      <Card title="Isolation plans">
        <PlanCards plans={a.plans} noAction={d.no_action_litres} chosen={chosen} onApprove={can && r.status === 'detected' ? (k) => act('approve', { plan: k }, 'Plan approved') : null} />
      </Card>

      <div className="grid two-one">
        <div className="stack">
          <Card title="Where to go">
            {topo.data ? <NetworkMap topo={topo.data} highlightZone={r.zone} valves={plan.valves} suspects={a.suspects.slice(0, 3).map((s) => s.junction)}
              pins={r.reports.map((x) => ({ junction: x.junction, tone: 'linked', title: KINDS[x.kind] }))} height={440} /> : <Loading error={topo.error} />}
          </Card>
          <Card title="Why this alarm" aside={a.loggers_down && <span className="muted">biggest pressure drops: {a.loggers_down.map((x) => `junction ${x.junction} (${x.drop_m} m)`).join(', ')}</span>}>
            <Evidence timeline={d.timeline} zone={r.zone} />
          </Card>
        </div>
        <div className="stack">
          <Card title="Crew message" aside={<Seg label="Message language" value={msgLang} onChange={setMsgLang} options={Object.keys(MESSAGE).map((l) => [l, l])} />}>
            <p className="message">{message}</p>
            <button className="btn" onClick={() => navigator.clipboard.writeText(message).then(() => toast('Message copied'), () => toast('Copy was blocked by the browser', 'bad'))}><Icon name="copy" />Copy message</button>
          </Card>
          <Card title="Crew and notes" aside={<span className="muted">{r.assignee ? `Assigned: ${r.assignee}` : 'Unassigned'}</span>}>
            {can ? <>
              {suggested && r.assignee !== suggested.name && r.status !== 'repaired' && <button className="suggest" onClick={() => act('assign', { text: suggested.name }, `${suggested.name} assigned`)}>
                <Icon name="truck" /><span>Suggested: <b>{suggested.name}</b><small>least busy, then nearest to zone {r.zone + 1}</small></span><span className="btn sm">Assign</span></button>}
              <label className="field"><span>Or choose a crew</span>
                <select aria-label="Crew" value={r.assignee} onChange={(e) => e.target.value && act('assign', { text: e.target.value }, 'Crew assigned')}>
                  <option value="">Choose crew…</option>{r.crew_order.map((c) => <option key={c.id} value={c.name} disabled={!c.on_duty}>{c.name}{c.on_duty ? ` · ${c.open_jobs} open` : ' · off duty'}</option>)}</select></label>
              <form className="inline" onSubmit={(e) => { e.preventDefault(); act('note', { text: note }, 'Note added'); setNote('') }}>
                <input value={note} maxLength={300} aria-label="Note" placeholder="Add a note from the field" onChange={(e) => setNote(e.target.value)} />
                <button className="btn" disabled={!note.trim()}>Add</button>
              </form>
            </> : <p className="muted">Viewers cannot change incidents.</p>}
          </Card>
          <Card title={`Resident reports (${r.reports.length})`}>
            {r.reports.length ? <ul className="feed">{r.reports.map((x) => <li key={x.ref}><span className="dot blue" /><span><b>{KINDS[x.kind]}</b> at junction {x.junction} <Sample on={x.sample} /><small>{x.note || 'no note'} · {x.ref} · {ago(x.created)}</small></span></li>)}</ul>
              : <p className="muted">No resident has reported anything in this zone.</p>}
          </Card>
          <Card title="History">
            <ul className="feed">{r.events.map((e) => <li key={e.id}><span className="dot" /><span><b>{e.who}</b> {e.action}{e.detail && `: ${e.detail}`}<small>{when(e.ts)}</small></span></li>)}</ul>
          </Card>
        </div>
      </div>
      {confirm && <Modal title={`Delete incident #${r.id}?`} onClose={() => setConfirm(false)}>
        <p>This removes the incident from the database. It cannot be undone.</p>
        <div className="modal-actions">
          <button className="btn" onClick={() => setConfirm(false)}>Cancel</button>
          <button className="btn danger" onClick={remove}>Delete incident</button>
        </div>
      </Modal>}
    </>
  )
}
