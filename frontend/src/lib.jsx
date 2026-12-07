import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { NavLink } from 'react-router-dom'

/* ---------------------------------------------------------------- API */
const TOKEN = 'jal_token'
export async function api(path, { method = 'GET', body, raw } = {}) {
  const headers = {}
  const t = localStorage.getItem(TOKEN)
  if (t) headers.Authorization = `Bearer ${t}`
  if (body) headers['Content-Type'] = 'application/json'
  let res
  try {
    res = await fetch(`/api${path}`, { method, headers, body: body ? JSON.stringify(body) : undefined })
  } catch {
    throw new Error('Cannot reach the server. Is "python run.py" running?')
  }
  if (res.status === 401 && t && !path.startsWith('/auth/login')) {
    localStorage.removeItem(TOKEN)
    window.location.assign('/login')
  }
  if (!res.ok) {
    const data = await res.json().catch(() => ({}))
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Please check the values and try again')
  }
  return raw ? res : res.json()
}

/* Load once, and again every `every` milliseconds while the tab is visible. */
export function useLoad(path, every = 0) {
  const [state, set] = useState({ data: null, error: '', at: 0 })
  const reload = useCallback(() => api(path)
    .then((data) => set({ data, error: '', at: Date.now() }))
    .catch((e) => set((s) => ({ ...s, error: e.message }))), [path])
  useEffect(() => {
    reload()
    if (!every) return
    const id = setInterval(() => { if (!document.hidden) reload() }, every)
    return () => clearInterval(id)
  }, [reload, every])
  return { ...state, reload }
}

export async function download(path, name) {
  const res = await api(path, { raw: true })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(await res.blob())
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}

/* --------------------------------------------------------- languages */
export const LANGS = { en: 'English', hi: 'हिन्दी', mr: 'मराठी' }
const WORDS = {
  Overview: ['सारांश', 'आढावा'], 'Leak Lab': ['रिसाव लैब', 'गळती लॅब'], Incidents: ['घटनाएँ', 'घटना'], Residents: ['नागरिक', 'नागरिक'],
  Network: ['नेटवर्क', 'जाळे'], Insights: ['विश्लेषण', 'विश्लेषण'], Admin: ['प्रशासन', 'प्रशासन'],
}

/* ------------------------------------------------------------ context */
const Ctx = createContext(null)
export const useApp = () => useContext(Ctx)

export function AppProvider({ children }) {
  const [user, setUser] = useState(null)
  const [ready, setReady] = useState(false)
  const [theme, setThemeState] = useState(localStorage.getItem('jal_theme') || 'light')
  const [lang, setLang] = useState(localStorage.getItem('jal_lang') || 'en')
  const [toasts, setToasts] = useState([])
  const next = useRef(1)

  useEffect(() => {
    if (!localStorage.getItem(TOKEN)) return setReady(true)
    api('/auth/me').then(setUser).catch(() => localStorage.removeItem(TOKEN)).finally(() => setReady(true))
  }, [])

  useEffect(() => {
    localStorage.setItem('jal_theme', theme)
    const mq = matchMedia('(prefers-color-scheme: dark)')
    const apply = () => { document.documentElement.dataset.theme = theme === 'system' ? (mq.matches ? 'dark' : 'light') : theme }
    apply()
    mq.addEventListener('change', apply)
    return () => mq.removeEventListener('change', apply)
  }, [theme])
  useEffect(() => { localStorage.setItem('jal_lang', lang); document.documentElement.lang = lang }, [lang])

  // The new theme spreads out from the button that was clicked.
  const setTheme = useCallback((value, event) => {
    if (!document.startViewTransition || !event || matchMedia('(prefers-reduced-motion: reduce)').matches) return setThemeState(value)
    const root = document.documentElement
    root.style.setProperty('--tx', `${event.clientX}px`)
    root.style.setProperty('--ty', `${event.clientY}px`)
    document.startViewTransition(() => {
      flushSync(() => setThemeState(value))
      root.dataset.theme = value === 'system' ? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light') : value
    })
  }, [])

  const toast = useCallback((message, tone = 'ok') => {
    const id = next.current++
    setToasts((t) => [...t.slice(-2), { id, message, tone }])
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 3600)
  }, [])

  const signIn = async (path, body) => {
    const r = await api(path, { method: 'POST', body })
    localStorage.setItem(TOKEN, r.token)
    setUser(r.user)
    return r.user
  }
  const signOut = async () => {
    await api('/auth/logout', { method: 'POST' }).catch(() => {})
    localStorage.removeItem(TOKEN)
    setUser(null)
  }
  const t = (w) => (lang === 'en' || !WORDS[w] ? w : WORDS[w][lang === 'hi' ? 0 : 1])

  return (
    <Ctx.Provider value={{ user, setUser, ready, theme, setTheme, lang, setLang, t, toast, signIn, signOut }}>
      {children}
      <div className="toasts" aria-live="polite">
        {toasts.map((x) => <div key={x.id} className={`toast ${x.tone}`}><Icon name={x.tone === 'ok' ? 'check' : 'alert'} />{x.message}</div>)}
      </div>
    </Ctx.Provider>
  )
}

/* -------------------------------------------------------------- icons */
const PATHS = {
  home: 'M3 11 12 4l9 7M5 10v10h5v-6h4v6h5V10', flask: 'M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3M7 15h10',
  pulse: 'M3 12h4l3-8 4 16 3-8h4', alert: 'M12 3 2 20h20zM12 10v4M12 17h.01', map: 'M9 4 3 6v14l6-2 6 2 6-2V4l-6 2zM9 4v14M15 6v14',
  chart: 'M4 4v16h16M8 16v-5M12 16V8M16 16v-3', gear: 'M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM12 2v3M12 19v3M4.9 4.9 7 7M17 17l2.1 2.1M2 12h3M19 12h3M4.9 19.1 7 17M17 7l2.1-2.1',
  users: 'M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21c0-4 3-6 7-6s7 2 7 6M16 4a4 4 0 0 1 0 7M18 15c3 .5 4 3 4 6', chat: 'M4 5h16v11H9l-5 4z',
  sun: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5 19 19M5 19l1.5-1.5M17.5 6.5 19 5',
  moon: 'M20 14.5A8.5 8.5 0 1 1 9.5 4 7 7 0 0 0 20 14.5z', monitor: 'M3 4h18v12H3zM8 20h8M12 16v4', bell: 'M6 16V10a6 6 0 0 1 12 0v6l2 2H4zM10 21h4',
  out: 'M9 4H4v16h5M16 8l4 4-4 4M20 12H9', search: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4-4', play: 'M7 4v16l13-8z', pause: 'M7 4v16M17 4v16',
  check: 'M4 12l5 5L20 6', x: 'M5 5l14 14M19 5 5 19', arrow: 'M4 12h16M14 6l6 6-6 6', back: 'M20 12H4M10 6l-6 6 6 6', download: 'M12 3v12M7 10l5 5 5-5M4 21h16',
  drop: 'M12 3C9 9 5 13 5 16a7 7 0 0 0 14 0c0-3-4-7-7-13z', valve: 'M3 8l9 4-9 4zM21 8l-9 4 9 4zM12 12V5M9 5h6',
  eye: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z', print: 'M7 9V3h10v6M7 17H4v-7h16v7h-3M7 14h10v7H7z',
  copy: 'M9 9h11v11H9zM5 15H4V4h11v1', trash: 'M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14', refresh: 'M20 11a8 8 0 1 0-2 6M20 4v7h-7',
  shield: 'M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z', truck: 'M3 6h11v10H3zM14 9h4l3 3v4h-7M7 16a2 2 0 1 0 0 4 2 2 0 0 0 0-4zM17 16a2 2 0 1 0 0 4 2 2 0 0 0 0-4z',
  pin: 'M12 21s7-6 7-11a7 7 0 0 0-14 0c0 5 7 11 7 11zM12 8a2 2 0 1 0 0 4 2 2 0 0 0 0-4z', db: 'M12 3c4.4 0 8 1.3 8 3s-3.6 3-8 3-8-1.3-8-3 3.6-3 8-3zM4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3',
}
export function Icon({ name, size = 18 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={PATHS[name] || PATHS.drop} />
    </svg>
  )
}

export const Logo = () => (
  <svg className="logo" viewBox="0 0 32 32" aria-hidden="true">
    <rect width="32" height="32" rx="7" />
    <path d="M16 6c-3 5.200-7 9-7 12.800a7 7 0 0 0 14 0c0-3.800-4-7.600-7-12.800z" />
    <path className="wave" d="M10.500 19.500q2.750-2.400 5.500 0t5.500 0" />
  </svg>
)

/* ------------------------------------------------------- small pieces */
export function ThemeSwitch() {
  const { theme, setTheme } = useApp()
  return (
    <div className="seg icons" role="group" aria-label="Theme">
      {[['light', 'sun'], ['system', 'monitor'], ['dark', 'moon']].map(([k, i]) => (
        <button key={k} type="button" className={theme === k ? 'on' : ''} onClick={(e) => setTheme(k, e)} title={`${k} theme`} aria-label={`${k} theme`}><Icon name={i} size={14} /></button>
      ))}
    </div>
  )
}

export function Seg({ value, onChange, options, label }) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map(([k, text]) => <button key={k} type="button" aria-pressed={value === k} className={value === k ? 'on' : ''} onClick={() => onChange(k)}>{text}</button>)}
    </div>
  )
}

export function Tabs({ items }) {
  return <nav className="tabs">{items.map(([to, text, end]) => <NavLink key={to} to={to} end={end}>{text}</NavLink>)}</nav>
}

export function CountUp({ value, digits = 0, suffix = '', prefix = '' }) {
  const [shown, set] = useState(0)
  const from = useRef(0)
  useEffect(() => {
    const start = performance.now(), a = from.current
    let raf
    const tick = (now) => {
      const k = Math.min(1, (now - start) / 700)
      const v = a + (value - a) * (1 - (1 - k) ** 3)
      set(v); from.current = v
      if (k < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    const done = setTimeout(() => { set(value); from.current = value }, 800)
    return () => { cancelAnimationFrame(raf); clearTimeout(done) }
  }, [value])
  return <>{prefix}{shown.toLocaleString('en-IN', { maximumFractionDigits: digits, minimumFractionDigits: digits })}{suffix}</>
}

export function PageHead({ title, sub, children }) {
  const { t } = useApp()
  return (
    <header className="page-head">
      <div><h1>{t(title)}</h1>{sub && <p>{sub}</p>}</div>
      <div className="head-actions">{children}</div>
    </header>
  )
}

/* A row of headline numbers inside one frame. */
export function Kpis({ items }) {
  return (
    <div className="kpis" style={{ '--n': items.length }}>
      {items.map((k) => {
        const Tag = k.onClick ? 'button' : 'div'
        return (
          <Tag key={k.label} className={`kpi ${k.tone || ''} ${k.active ? 'active' : ''}`} onClick={k.onClick}>
            <span className="kpi-label">{k.label}</span>
            <span className="kpi-value">{k.value}</span>
            <span className="kpi-note">{k.note}</span>
            {k.spark && <Spark values={k.spark} />}
          </Tag>
        )
      })}
    </div>
  )
}

export function Spark({ values }) {
  const top = Math.max(1e-9, ...values)
  const pts = values.map((v, i) => `${(i / Math.max(1, values.length - 1)) * 100},${26 - (v / top) * 24}`).join(' ')
  return <svg className="spark" viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true"><polyline points={`0,28 ${pts} 100,28`} className="area" /><polyline points={pts} className="line" pathLength="1" /></svg>
}

export function Card({ title, aside, children, className = '', flush }) {
  return (
    <section className={`card ${flush ? 'flush' : ''} ${className}`}>
      {(title || aside) && <div className="card-head"><h3>{title}</h3>{aside}</div>}
      {children}
    </section>
  )
}

export const Badge = ({ status }) => <span className={`badge s-${status.replace(/ /g, '-')}`}>{status}</span>
export const Priority = ({ level }) => <span className={`prio ${level}`} title={{ P1: 'Large: 60 L/s or more', P2: 'Medium', P3: 'Small: under 25 L/s' }[level]}>{level}</span>
export const Sample = ({ on }) => (on ? <span className="sample" title="Invented history shown on first run">sample</span> : null)
export const Loading = ({ error }) => (error ? <div className="empty error">{error}</div> : <div className="skeleton" aria-label="Loading"><i /><i /><i /></div>)

export function Modal({ title, onClose, children }) {
  useEffect(() => {
    const key = (e) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [onClose])
  return (
    <div className="overlay" onMouseDown={onClose}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={title} onMouseDown={(e) => e.stopPropagation()}>
        <div className="modal-head"><h3>{title}</h3><button className="icon-btn" onClick={onClose} aria-label="Close"><Icon name="x" /></button></div>
        {children}
      </div>
    </div>
  )
}

export const pct = (v, d = 1) => `${(v * 100).toFixed(d)}%`
// A model score is never certainty, so don't print 100%.
export const conf = (v, d = 0) => (v > 0.99 ? '>99%' : pct(v, d))
export const num = (v) => Math.round(v).toLocaleString('en-IN')
export const kl = (litres) => (litres >= 1e6 ? `${(litres / 1e6).toFixed(2)} ML` : `${num(litres / 1000)} kL`)
export const hhmm = (h) => `${String(Math.floor(h)).padStart(2, '0')}:${String(Math.round((h % 1) * 60)).padStart(2, '0')}`
export const when = (ts) => new Date(ts * 1000).toLocaleString('en-IN', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })
export const ago = (ts) => {
  const s = Math.max(0, Date.now() / 1000 - ts)
  return s < 60 ? 'just now' : s < 3600 ? `${Math.floor(s / 60)} min ago` : s < 86400 ? `${Math.floor(s / 3600)} h ago` : `${Math.floor(s / 86400)} d ago`
}
export const KINDS = { leak: 'Visible leak', no_water: 'No water', low_pressure: 'Low pressure', dirty_water: 'Dirty water' }
export const ZONE_COLORS = ['#3b6fe0', '#0f9d94', '#8663d6', '#d9752f', '#bd4a86', '#4f9440', '#a98d14', '#5560c8', '#c4554a', '#2f8db5']
