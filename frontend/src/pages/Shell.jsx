import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { ago, Icon, Logo, Priority, ThemeSwitch, useApp, useLoad } from '../lib.jsx'

const NAV = [['/app', 'Overview', 'home'], ['/app/lab', 'Leak Lab', 'flask'], ['/app/incidents', 'Incidents', 'alert'], ['/app/reports', 'Residents', 'chat'],
  ['/app/network', 'Network', 'map'], ['/app/insights', 'Insights', 'chart'], ['/app/admin', 'Admin', 'gear']]
const JUMPS = [...NAV, ['/app/lab/live', 'Live sensor node', 'pulse'], ['/app/incidents/board', 'Dispatch board', 'truck'], ['/app/network/zones', 'Zones', 'map'],
  ['/app/network/risk', 'Pipe risk', 'shield'], ['/app/insights/models', 'Model results', 'chart'], ['/app/insights/planner', 'Sensor planner', 'chart'],
  ['/app/admin/team', 'Team and crews', 'users'], ['/app/admin/activity', 'Activity log', 'eye'], ['/app/admin/system', 'System health', 'db'], ['/report', 'Resident report page', 'pin']]

function Palette({ onClose }) {
  const [q, set] = useState('')
  const [i, setI] = useState(0)
  const go = useNavigate()
  const found = JUMPS.filter((x) => x[1].toLowerCase().includes(q.toLowerCase())).slice(0, 8)
  const open = (x) => { go(x[0]); onClose() }
  return (
    <div className="overlay top" onMouseDown={onClose}>
      <div className="palette" role="dialog" aria-label="Jump to a page" onMouseDown={(e) => e.stopPropagation()}>
        <div className="input"><Icon name="search" /><input autoFocus placeholder="Jump to…" value={q} onChange={(e) => { set(e.target.value); setI(0) }}
          onKeyDown={(e) => {
            if (e.key === 'Escape') onClose()
            if (e.key === 'ArrowDown') { e.preventDefault(); setI(Math.min(found.length - 1, i + 1)) }
            if (e.key === 'ArrowUp') { e.preventDefault(); setI(Math.max(0, i - 1)) }
            if (e.key === 'Enter' && found[i]) open(found[i])
          }} /></div>
        {found.map((x, k) => <button key={x[0]} className={k === i ? 'on' : ''} onMouseEnter={() => setI(k)} onClick={() => open(x)}><Icon name={x[2]} />{x[1]}</button>)}
        {!found.length && <p className="muted pad">Nothing matches.</p>}
      </div>
    </div>
  )
}

export default function Shell() {
  const { user, signOut, t, toast } = useApp()
  const [palette, setPalette] = useState(false)
  const [bell, setBell] = useState(false)
  const go = useNavigate()
  const { pathname } = useLocation()
  const dash = useLoad('/dashboard', 12000)
  const queue = dash.data?.queue || []
  const waiting = queue.filter((r) => r.status === 'detected')

  useEffect(() => { setBell(false); window.scrollTo(0, 0); dash.reload() }, [pathname]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const key = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setPalette((p) => !p) }
      if (e.key === 'Escape') setBell(false)
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [])

  const section = '/' + pathname.split('/').slice(1, 3).join('/')
  return (
    <div className="shell">
      <aside className="rail">
        <NavLink to="/" className="rail-brand" aria-label="JalRakshak home"><Logo /></NavLink>
        <nav aria-label="Main">
          {NAV.map(([to, label, icon]) => (
            <NavLink key={to} to={to} end={to === '/app'}>
              <span className="rail-icon"><Icon name={icon} size={20} />{label === 'Incidents' && waiting.length > 0 && <i>{waiting.length}</i>}</span>
              <span>{t(label)}</span>
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="main">
        <header className="top">
          <span className="top-title">JalRakshak <em>control room</em></span>
          <button className={`status-pill ${waiting.length ? 'bad' : 'good'}`} onClick={() => go('/app/incidents')}>
            <i />{waiting.length ? `${waiting.length} alarm${waiting.length > 1 ? 's' : ''} waiting for a decision` : `All alarms handled · ${queue.length} in progress`}
          </button>
          <div className="top-right">
            <button className="search-btn" onClick={() => setPalette(true)}><Icon name="search" size={15} /><span>Jump to</span><kbd>Ctrl K</kbd></button>
            <ThemeSwitch />
            <div className="bell">
              <button className="icon-btn" onClick={() => setBell(!bell)} aria-label="Alerts" aria-expanded={bell}><Icon name="bell" />{waiting.length > 0 && <i>{waiting.length}</i>}</button>
              {bell && <div className="dropdown">
                <h4>Waiting for a decision</h4>
                {waiting.slice(0, 6).map((a) => <button key={a.id} onClick={() => go(`/app/incidents/${a.id}`)}><Priority level={a.priority} />Zone {a.zone + 1} · #{a.id}<small>{ago(a.created)}</small></button>)}
                {!waiting.length && <p className="muted pad">All clear.</p>}
              </div>}
            </div>
            <button className="who" onClick={() => go('/app/admin')} title="Profile and settings">
              <span className="avatar">{user.name.split(' ').map((w) => w[0]).slice(0, 2).join('')}</span>
              <span className="who-text">{user.name}<small>{user.role}</small></span>
            </button>
            <button className="icon-btn" onClick={async () => { await signOut(); toast('Signed out'); go('/login') }} aria-label="Sign out" title="Sign out"><Icon name="out" /></button>
          </div>
        </header>
        <main className="content" key={section}><Outlet /></main>
      </div>
      {palette && <Palette onClose={() => setPalette(false)} />}
    </div>
  )
}
