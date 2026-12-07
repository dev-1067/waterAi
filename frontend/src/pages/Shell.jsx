import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { api, Bindu, Icon, LANGS, ThemeSwitch, useApp, when } from '../lib.jsx'

const NAV = [
  ['Overview', [['/app', 'Dashboard', 'grid']]],
  ['Operations', [['/app/lab', 'Leak Lab', 'flask'], ['/app/live', 'Live Node', 'pulse'], ['/app/incidents', 'Incidents', 'alert']]],
  ['Network', [['/app/network', 'Network Map', 'map'], ['/app/zones', 'Zones', 'layers']]],
  ['Intelligence', [['/app/models', 'Models', 'chip'], ['/app/planner', 'Sensor Planner', 'coins']]],
  ['Admin', [['/app/team', 'Team', 'users', 'admin'], ['/app/activity', 'Activity Log', 'list'], ['/app/settings', 'Settings', 'gear']]],
]
const TIPS = ['Press Ctrl + K to jump to any page.', 'Click any junction on the map to start a leak there.', 'Approve a plan only after checking who loses water.', 'The Sensor Planner shows what extra meters buy.']

function Palette({ onClose, items }) {
  const [q, set] = useState('')
  const [i, setI] = useState(0)
  const go = useNavigate()
  const found = items.filter((x) => x[1].toLowerCase().includes(q.toLowerCase()))
  const open = (x) => { go(x[0]); onClose() }
  return (
    <div className="overlay top" onMouseDown={onClose}>
      <div className="palette" onMouseDown={(e) => e.stopPropagation()}>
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
  const { user, signOut, t, lang, setLang, toast } = useApp()
  const [open, setOpen] = useState(false)
  const [palette, setPalette] = useState(false)
  const [bell, setBell] = useState(false)
  const [alerts, setAlerts] = useState([])
  const [tip, setTip] = useState(0)
  const go = useNavigate()
  const { pathname } = useLocation()
  const items = NAV.flatMap((g) => g[1]).filter((x) => !x[3] || user.role === x[3])

  useEffect(() => {
    setOpen(false); setBell(false); window.scrollTo(0, 0)
    api('/incidents?status=detected').then(setAlerts).catch(() => {})
  }, [pathname])
  useEffect(() => {
    const key = (e) => { if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); setPalette((p) => !p) } }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [])

  return (
    <div className="shell">
      <aside className={`side ${open ? 'open' : ''}`}>
        <NavLink to="/" className="brand"><span className="logo"><Icon name="drop" /></span>JalRakshak</NavLink>
        <nav>
          {NAV.map(([group, links]) => (
            <div key={group}>
              <h4>{t(group)}</h4>
              {links.filter((x) => !x[3] || user.role === x[3]).map(([to, label, icon]) => (
                <NavLink key={to} to={to} end={to === '/app'}><Icon name={icon} />{t(label)}
                  {label === 'Incidents' && alerts.length > 0 && <span className="count">{alerts.length}</span>}</NavLink>
              ))}
            </div>
          ))}
        </nav>
        <button className="tip" onClick={() => setTip((tip + 1) % TIPS.length)} title="Next tip">
          <Bindu size={30} /><span><b>Tip</b>{TIPS[tip]}</span>
        </button>
      </aside>
      {open && <div className="scrim" onClick={() => setOpen(false)} />}
      <div className="main">
        <header className="top">
          <button className="icon-btn menu" onClick={() => setOpen(true)} aria-label="Open menu"><Icon name="menu" /></button>
          <button className="search-btn" onClick={() => setPalette(true)}><Icon name="search" size={15} /><span>Search pages</span><kbd>Ctrl K</kbd></button>
          <div className="top-right">
            <div className="seg lang">{Object.entries(LANGS).map(([k, v]) => <button key={k} className={lang === k ? 'on' : ''} onClick={() => setLang(k)}>{v}</button>)}</div>
            <ThemeSwitch />
            <div className="bell">
              <button className="icon-btn" onClick={() => setBell(!bell)} aria-label="Alerts"><Icon name="bell" />{alerts.length > 0 && <i>{alerts.length}</i>}</button>
              {bell && <div className="dropdown">
                <h4>Waiting for a decision</h4>
                {alerts.slice(0, 5).map((a) => <button key={a.id} onClick={() => go(`/app/incidents/${a.id}`)}><span className="dot red" />Zone {a.zone + 1} · incident #{a.id}<small>{when(a.created)}</small></button>)}
                {!alerts.length && <p className="muted pad">All clear.</p>}
              </div>}
            </div>
            <button className="who" onClick={() => go('/app/settings')} title="Profile">
              <span className="avatar">{user.name.split(' ').map((w) => w[0]).slice(0, 2).join('')}</span>
              <span className="who-text">{user.name}<small>{user.role}</small></span>
            </button>
            <button className="icon-btn" onClick={async () => { await signOut(); toast('Signed out'); go('/login') }} aria-label="Sign out" title="Sign out"><Icon name="out" /></button>
          </div>
        </header>
        <div className="content" key={pathname}><Outlet /></div>
      </div>
      {palette && <Palette items={items} onClose={() => setPalette(false)} />}
    </div>
  )
}
