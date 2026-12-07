import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, Icon, LANGS, Loading, Modal, PageHead, ThemeSwitch, useApp, useLoad, when } from '../lib.jsx'

export function Team() {
  const { user, toast } = useApp()
  const { data, error, reload } = useLoad('/users')
  const [remove, setRemove] = useState(null)
  if (user.role !== 'admin') return <><PageHead title="Team" /><div className="note">Only admins can manage the team.</div></>
  if (!data) return <Loading error={error} />
  const locked = (u) => u.id === user.id || /@jalrakshak\.app$/.test(u.email)
  const run = async (fn, ok) => { try { await fn(); toast(ok); reload() } catch (e) { toast(e.message, 'bad') } }
  return (
    <>
      <PageHead title="Team" sub="Admins change settings, operators act on incidents, viewers only look." />
      <section className="card"><div className="table-wrap"><table>
        <thead><tr><th>Name</th><th>Email</th><th>Joined</th><th>Role</th><th /></tr></thead>
        <tbody>{data.map((u) => (
          <tr key={u.id}><td>{u.name}</td><td>{u.email}</td><td>{when(u.created)}</td>
            <td><select value={u.role} disabled={locked(u)} aria-label={`Role of ${u.name}`} onChange={(e) => run(() => api(`/users/${u.id}`, { method: 'PATCH', body: { role: e.target.value } }), 'Role updated')}><option>admin</option><option>operator</option><option>viewer</option></select></td>
            <td>{locked(u) ? <span className="muted">protected</span> : <button className="btn ghost sm" onClick={() => setRemove(u)}><Icon name="trash" size={14} />Remove</button>}</td>
          </tr>))}</tbody>
      </table></div></section>
      {remove && <Modal title={`Remove ${remove.name}?`} onClose={() => setRemove(null)}>
        <p>Their account is deleted and they are signed out.</p>
        <div className="modal-actions"><button className="btn ghost" onClick={() => setRemove(null)}>Cancel</button>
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
      <PageHead title="Activity Log" sub="Who did what, and when.">
        <div className="input"><Icon name="search" /><input placeholder="Filter activity" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <button className="btn ghost" onClick={reload}><Icon name="refresh" />Refresh</button>
      </PageHead>
      <section className="card"><div className="table-wrap"><table>
        <thead><tr><th>When</th><th>Who</th><th>Action</th><th>Incident</th><th>Detail</th></tr></thead>
        <tbody>{rows.map((e) => <tr key={e.id}><td>{when(e.ts)}</td><td>{e.who}</td><td>{e.action}</td><td>{e.incident_id ? <Link to={`/app/incidents/${e.incident_id}`}>#{e.incident_id}</Link> : '—'}</td><td>{e.detail}</td></tr>)}</tbody>
      </table></div>{!rows.length && <p className="empty">Nothing matches.</p>}</section>
    </>
  )
}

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
  const num = (key, label, step = 1) => <label className="field"><span>{label}</span><input type="number" min="0" step={step} disabled={!admin} value={f[key]} onChange={(e) => setForm({ ...f, [key]: e.target.value === '' ? '' : Number(e.target.value) })} /></label>
  const saveOps = () => send('/settings', 'PUT', {
    water_cost_per_kl: f.water_cost_per_kl || 0, approval_delay_h: f.approval_delay_h || 0,
    pressure_logger_cost: f.pressure_logger_cost || 0, flow_meter_cost: f.flow_meter_cost || 0,
  }, 'Settings saved', () => { setForm(null); s.reload() })
  return (
    <>
      <PageHead title="Settings" sub={`Signed in as ${user.email} (${user.role})`} />
      <div className="grid halves">
        <section className="card">
          <h3>Profile</h3>
          <form onSubmit={(e) => { e.preventDefault(); send('/auth/me', 'PATCH', { name }, 'Name saved', setUser) }}>
            <label className="field"><span>Display name</span><input value={name} maxLength={60} onChange={(e) => setName(e.target.value)} /></label>
            <button className="btn primary" disabled={!name.trim()}>Save name</button>
          </form>
          <form onSubmit={(e) => { e.preventDefault(); send('/auth/me', 'PATCH', pw, 'Password changed', () => setPw({ old_password: '', new_password: '' })) }}>
            <label className="field"><span>Current password</span><input type="password" autoComplete="current-password" value={pw.old_password} onChange={(e) => setPw({ ...pw, old_password: e.target.value })} /></label>
            <label className="field"><span>New password</span><input type="password" autoComplete="new-password" value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} /></label>
            <button className="btn ghost" disabled={!pw.old_password || !pw.new_password}>Change password</button>
          </form>
          <h3>Appearance</h3>
          <div className="field"><span>Theme</span><ThemeSwitch /></div>
          <div className="field"><span>Language for menu and headings</span><div className="seg">{Object.entries(LANGS).map(([k, v]) => <button key={k} className={lang === k ? 'on' : ''} onClick={() => setLang(k)}>{v}</button>)}</div></div>
        </section>
        <section className="card">
          <h3>Operations</h3>
          {num('water_cost_per_kl', 'Water value (₹ per kL, assumption)')}
          {num('approval_delay_h', 'Delay between alarm and valve closing (hours)', 0.5)}
          {num('pressure_logger_cost', 'Pressure logger price (₹, assumption)')}
          {num('flow_meter_cost', 'Flow meter price (₹, assumption)')}
          {admin ? <button className="btn primary" onClick={saveOps}>Save settings</button> : <p className="muted">Only admins can change these.</p>}
          {admin && <><h3>Field device key</h3>
            <p className="message">{reveal ? s.data.device_key : '•'.repeat(20)}</p>
            <button className="btn ghost" onClick={() => setReveal(!reveal)}><Icon name="eye" />{reveal ? 'Hide key' : 'Show key'}</button></>}
        </section>
      </div>
    </>
  )
}
