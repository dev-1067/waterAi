import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, Card, download, Icon, Kpis, LANGS, Loading, Modal, PageHead, pct, Seg, Tabs, ThemeSwitch, useApp, useLoad, when } from '../lib.jsx'

const AdminTabs = () => {
  const { user } = useApp()
  const items = [['/app/admin', 'Settings', true], ['/app/admin/team', 'Team and crews'], ['/app/admin/activity', 'Activity log'], ['/app/admin/system', 'System']]
  return <Tabs items={user.role === 'admin' ? items : items.filter((x) => x[1] === 'Settings' || x[1] === 'Activity log')} />
}
const AdminsOnly = () => <><PageHead title="Admin"><AdminTabs /></PageHead><div className="note">Only admins can see this page.</div></>

export function Settings() {
  const { user, setUser, toast, lang, setLang } = useApp()
  const s = useLoad('/settings')
  const [name, setName] = useState(user.name)
  const [pw, setPw] = useState({ old_password: '', new_password: '' })
  const [form, setForm] = useState(null)
  const [reveal, setReveal] = useState(false)
  if (!s.data) return <Loading error={s.error} />
  const f = form || s.data
  const admin = user.role === 'admin'
  const send = async (path, method, body, ok, after) => { try { const r = await api(path, { method, body }); toast(ok); after?.(r) } catch (e) { toast(e.message, 'bad') } }
  const field = (key, label, step = 1) => <label className="field"><span>{label}</span><input type="number" min="0" step={step} disabled={!admin} value={f[key]} onChange={(e) => setForm({ ...f, [key]: e.target.value === '' ? '' : Number(e.target.value) })} /></label>
  const saveOps = () => send('/settings', 'PUT', {
    water_cost_per_kl: f.water_cost_per_kl || 0, approval_delay_h: f.approval_delay_h || 0, litres_per_person: f.litres_per_person || 135,
    pressure_logger_cost: f.pressure_logger_cost || 0, flow_meter_cost: f.flow_meter_cost || 0,
  }, 'Settings saved', () => { setForm(null); s.reload() })
  return (
    <>
      <PageHead title="Admin" sub={`Signed in as ${user.email} (${user.role})`}><AdminTabs /></PageHead>
      <div className="grid thirds">
        <Card title="Profile">
          <form onSubmit={(e) => { e.preventDefault(); send('/auth/me', 'PATCH', { name }, 'Name saved', setUser) }}>
            <label className="field"><span>Display name</span><input value={name} maxLength={60} onChange={(e) => setName(e.target.value)} /></label>
            <button className="btn primary" disabled={!name.trim()}>Save name</button>
          </form>
          <form onSubmit={(e) => { e.preventDefault(); send('/auth/me', 'PATCH', pw, 'Password changed', () => setPw({ old_password: '', new_password: '' })) }}>
            <label className="field"><span>Current password</span><input type="password" autoComplete="current-password" value={pw.old_password} onChange={(e) => setPw({ ...pw, old_password: e.target.value })} /></label>
            <label className="field"><span>New password</span><input type="password" autoComplete="new-password" value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} /></label>
            <button className="btn" disabled={!pw.old_password || !pw.new_password}>Change password</button>
          </form>
        </Card>
        <Card title="Operating assumptions">
          {field('water_cost_per_kl', 'Water value (₹ per kL)')}
          {field('litres_per_person', 'Water per person per day (litres)')}
          {field('approval_delay_h', 'Delay between alarm and valve closing (hours)', 0.5)}
          {field('pressure_logger_cost', 'Pressure logger price (₹)')}
          {field('flow_meter_cost', 'Flow meter price (₹)')}
          {admin ? <button className="btn primary" onClick={saveOps}>Save settings</button> : <p className="muted">Only admins can change these.</p>}
        </Card>
        <div className="stack">
          <Card title="Appearance">
            <div className="field"><span>Theme</span><ThemeSwitch /></div>
            <div className="field"><span>Language for menu, headings and the public page</span><Seg label="Language" value={lang} onChange={setLang} options={Object.entries(LANGS)} /></div>
          </Card>
          {admin && <Card title="Field device key">
            <p className="muted">A gateway sends this in the X-Device-Key header.</p>
            <p className="message mono">{reveal ? s.data.device_key : '•'.repeat(20)}</p>
            <button className="btn" onClick={() => setReveal(!reveal)}><Icon name="eye" />{reveal ? 'Hide key' : 'Show key'}</button>
          </Card>}
        </div>
      </div>
    </>
  )
}

export function Team() {
  const { user } = useApp()
  return user.role === 'admin' ? <TeamPage /> : <AdminsOnly />
}

function TeamPage() {
  const { user, toast } = useApp()
  const users = useLoad('/users')
  const crews = useLoad('/crews')
  const [remove, setRemove] = useState(null)
  const [crew, setCrew] = useState({ name: '', base_zone: 0 })
  if (!users.data || !crews.data) return <Loading error={users.error || crews.error} />
  const locked = (u) => u.id === user.id || /@jalrakshak\.app$/.test(u.email)
  const run = async (fn, ok) => { try { await fn(); toast(ok); users.reload(); crews.reload() } catch (e) { toast(e.message, 'bad') } }
  return (
    <>
      <PageHead title="Admin" sub="Admins change settings, operators act on incidents, viewers only look."><AdminTabs /></PageHead>
      <div className="grid two-one">
        <Card title={`People (${users.data.length})`}><div className="table-wrap"><table>
          <thead><tr><th>Name</th><th>Email</th><th>Joined</th><th>Role</th><th /></tr></thead>
          <tbody>{users.data.map((u) => (
            <tr key={u.id}><td>{u.name}</td><td>{u.email}</td><td>{when(u.created)}</td>
              <td><select value={u.role} disabled={locked(u)} aria-label={`Role of ${u.name}`} onChange={(e) => run(() => api(`/users/${u.id}`, { method: 'PATCH', body: { role: e.target.value } }), 'Role updated')}><option>admin</option><option>operator</option><option>viewer</option></select></td>
              <td>{locked(u) ? <span className="muted">protected</span> : <button className="btn sm" onClick={() => setRemove(u)}><Icon name="trash" size={14} />Remove</button>}</td>
            </tr>))}</tbody>
        </table></div></Card>
        <Card title="Field crews">
          <ul className="feed">{crews.data.map((c) => <li key={c.id}><span className={`dot ${c.on_duty ? 'green' : ''}`} /><span><b>{c.name}</b><small>zone {c.base_zone + 1} · {c.open_jobs} open · {c.on_duty ? 'on duty' : 'off duty'}</small></span></li>)}</ul>
          <form onSubmit={(e) => { e.preventDefault(); run(() => api('/crews', { method: 'POST', body: crew }), `${crew.name} added`); setCrew({ name: '', base_zone: 0 }) }}>
            <label className="field"><span>New crew name</span><input value={crew.name} maxLength={30} onChange={(e) => setCrew({ ...crew, name: e.target.value })} /></label>
            <label className="field"><span>Base zone</span><select value={crew.base_zone} onChange={(e) => setCrew({ ...crew, base_zone: Number(e.target.value) })}>{[...Array(10)].map((_, z) => <option key={z} value={z}>Zone {z + 1}</option>)}</select></label>
            <button className="btn primary" disabled={crew.name.trim().length < 2}>Add crew</button>
          </form>
        </Card>
      </div>
      {remove && <Modal title={`Remove ${remove.name}?`} onClose={() => setRemove(null)}>
        <p>Their account is deleted and they are signed out.</p>
        <div className="modal-actions"><button className="btn" onClick={() => setRemove(null)}>Cancel</button>
          <button className="btn danger" onClick={() => { run(() => api(`/users/${remove.id}`, { method: 'DELETE' }), 'User removed'); setRemove(null) }}>Remove user</button></div>
      </Modal>}
    </>
  )
}

export function Activity() {
  const { data, error, reload } = useLoad('/events')
  const [q, setQ] = useState('')
  if (!data) return <Loading error={error} />
  const rows = data.filter((e) => `${e.who} ${e.action} ${e.detail}`.toLowerCase().includes(q.toLowerCase()))
  return (
    <>
      <PageHead title="Admin" sub="Who did what, and when. The last 300 entries.">
        <AdminTabs />
        <div className="input"><Icon name="search" /><input aria-label="Filter activity" placeholder="Filter activity" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <button className="btn" onClick={reload}><Icon name="refresh" />Refresh</button>
      </PageHead>
      <Card><div className="table-wrap"><table>
        <thead><tr><th>When</th><th>Who</th><th>Action</th><th>Incident</th><th>Detail</th></tr></thead>
        <tbody>{rows.map((e) => <tr key={e.id}><td>{when(e.ts)}</td><td>{e.who}</td><td>{e.action}</td><td>{e.incident_id ? <Link to={`/app/incidents/${e.incident_id}`}>#{e.incident_id}</Link> : '—'}</td><td className="wrap">{e.detail}</td></tr>)}</tbody>
      </table></div>{!rows.length && <p className="empty">Nothing matches.</p>}</Card>
    </>
  )
}

export function System() {
  const { user } = useApp()
  return user.role === 'admin' ? <SystemPage /> : <AdminsOnly />
}

function SystemPage() {
  const { toast } = useApp()
  const { data, error, reload } = useLoad('/system', 15000)
  if (!data) return <Loading error={error} />
  const d = data.database
  const backup = () => download('/system/backup', 'jalrakshak-backup.db').then(() => toast('Backup downloaded'), (e) => toast(e.message, 'bad'))
  return (
    <>
      <PageHead title="Admin" sub="Health of the server, database and models.">
        <AdminTabs />
        <button className="btn" onClick={reload}><Icon name="refresh" />Refresh</button>
        <a className="btn" href="/docs" target="_blank" rel="noreferrer">API reference</a>
        <button className="btn primary" onClick={backup}><Icon name="download" />Download backup</button>
      </PageHead>
      <Kpis items={[
        { label: 'Server up', tone: 'good', value: data.uptime_s < 3600 ? `${Math.round(data.uptime_s / 60)} min` : `${(data.uptime_s / 3600).toFixed(1)} h`, note: 'since last start' },
        { label: 'Integrity check', tone: d.integrity === 'ok' ? 'good' : 'bad', value: d.integrity === 'ok' ? 'Passed' : 'Failed', note: 'PRAGMA quick_check' },
        { label: 'Database', value: `${d.size_kb.toLocaleString('en-IN')} KB`, note: `${d.engine}, ${d.journal.toUpperCase()} mode` },
        { label: 'Schema version', value: d.schema_version, note: 'migrated automatically on start' },
      ]} />
      <div className="grid halves">
        <Card title="Rows per table"><div className="table-wrap"><table><thead><tr><th>Table</th><th>Rows</th></tr></thead>
          <tbody>{Object.entries(d.rows).map(([k, v]) => <tr key={k}><td><code>{k}</code></td><td>{v.toLocaleString('en-IN')}</td></tr>)}</tbody></table></div></Card>
        <Card title="Models loaded from disk"><div className="table-wrap"><table><thead><tr><th>Layout</th><th>File</th><th>Detection</th><th>Zone</th></tr></thead>
          <tbody>{data.models.map((m) => <tr key={m.layout}><td>{m.layout}</td><td>{m.file_kb.toLocaleString('en-IN')} KB</td><td>{pct(m.detect)}</td><td>{pct(m.zone_top1)}</td></tr>)}</tbody></table></div></Card>
      </div>
    </>
  )
}
