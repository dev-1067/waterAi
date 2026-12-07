import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'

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

export function useLoad(path, deps = []) {
  const [state, set] = useState({ data: null, error: '', loading: true })
  const reload = useCallback(() => {
    api(path).then((data) => set({ data, error: '', loading: false }))
      .catch((e) => set((s) => ({ ...s, error: e.message, loading: false })))
  }, [path])
  useEffect(() => { reload() }, [reload, ...deps]) // eslint-disable-line
  return { ...state, reload }
}

/* --------------------------------------------------------- languages */
export const LANGS = { en: 'EN', hi: 'हिं', mr: 'मरा' }
const WORDS = {
  Dashboard: ['डैशबोर्ड', 'डॅशबोर्ड'], 'Leak Lab': ['रिसाव लैब', 'गळती लॅब'], 'Live Node': ['लाइव सेंसर', 'थेट सेन्सर'],
  Incidents: ['घटनाएँ', 'घटना'], 'Network Map': ['नेटवर्क नक्शा', 'जाळे नकाशा'], Zones: ['ज़ोन', 'विभाग'],
  Models: ['मॉडल', 'मॉडेल'], 'Sensor Planner': ['सेंसर योजना', 'सेन्सर नियोजन'], Team: ['टीम', 'संघ'],
  'Activity Log': ['गतिविधि', 'नोंदी'], Settings: ['सेटिंग्स', 'सेटिंग्ज'], Overview: ['सारांश', 'आढावा'],
  Operations: ['संचालन', 'कामकाज'], Network: ['नेटवर्क', 'जाळे'], Intelligence: ['बुद्धिमत्ता', 'बुद्धिमत्ता'],
  Admin: ['प्रशासन', 'प्रशासन'],
}

/* ------------------------------------------------------------ context */
const Ctx = createContext(null)
export const useApp = () => useContext(Ctx)

export function AppProvider({ children }) {
  const [user, setUser] = useState(null)
  const [ready, setReady] = useState(false)
  const [theme, setTheme] = useState(localStorage.getItem('jal_theme') || 'light')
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
  useEffect(() => { localStorage.setItem('jal_lang', lang) }, [lang])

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
  grid: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z', flask: 'M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3M7 15h10',
  pulse: 'M3 12h4l3-8 4 16 3-8h4', alert: 'M12 3 2 20h20zM12 10v4M12 17h.01', map: 'M9 4 3 6v14l6-2 6 2 6-2V4l-6 2zM9 4v14M15 6v14',
  layers: 'M12 3 2 8l10 5 10-5zM2 13l10 5 10-5', chip: 'M7 7h10v10H7zM10 2v3M14 2v3M10 19v3M14 19v3M2 10h3M2 14h3M19 10h3M19 14h3',
  coins: 'M12 3c4.4 0 8 1.3 8 3s-3.6 3-8 3-8-1.3-8-3 3.6-3 8-3zM4 6v6c0 1.700 3.600 3 8 3s8-1.300 8-3V6M4 12v6c0 1.700 3.600 3 8 3s8-1.300 8-3v-6',
  users: 'M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21c0-4 3-6 7-6s7 2 7 6M16 4a4 4 0 0 1 0 7M18 15c3 .500 4 3 4 6',
  list: 'M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01', gear: 'M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM12 2v3M12 19v3M4.900 4.900 7 7M17 17l2.100 2.100M2 12h3M19 12h3M4.900 19.100 7 17M17 7l2.100-2.100',
  sun: 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.500 1.500M17.500 17.500 19 19M5 19l1.500-1.500M17.500 6.500 19 5',
  moon: 'M20 14.500A8.500 8.500 0 1 1 9.500 4 7 7 0 0 0 20 14.500z', monitor: 'M3 4h18v12H3zM8 20h8M12 16v4', bell: 'M6 16V10a6 6 0 0 1 12 0v6l2 2H4zM10 21h4',
  out: 'M9 4H4v16h5M16 8l4 4-4 4M20 12H9', search: 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM20 20l-4-4', play: 'M7 4v16l13-8z', pause: 'M7 4v16M17 4v16',
  check: 'M4 12l5 5L20 6', x: 'M5 5l14 14M19 5 5 19', arrow: 'M4 12h16M14 6l6 6-6 6', back: 'M20 12H4M10 6l-6 6 6 6', download: 'M12 3v12M7 10l5 5 5-5M4 21h16',
  drop: 'M12 3C9 9 5 13 5 16a7 7 0 0 0 14 0c0-3-4-7-7-13z', valve: 'M3 8l9 4-9 4zM21 8l-9 4 9 4zM12 12V5M9 5h6', menu: 'M4 6h16M4 12h16M4 18h16',
  eye: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z', mail: 'M3 5h18v14H3zM3 6l9 7 9-7', lock: 'M5 11h14v10H5zM8 11V7a4 4 0 0 1 8 0v4',
  user: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c0-4 4-6 8-6s8 2 8 6', print: 'M7 9V3h10v6M7 17H4v-7h16v7h-3M7 14h10v7H7z', copy: 'M9 9h11v11H9zM5 15H4V4h11v1',
  trash: 'M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14', refresh: 'M20 11a8 8 0 1 0-2 6M20 4v7h-7', shield: 'M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z',
}
export function Icon({ name, size = 18 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={PATHS[name] || PATHS.drop} />
    </svg>
  )
}

/* ------------------------------------------------------- small pieces */
export function Bindu({ size = 96, mood = 'calm' }) {
  return (
    <svg className={`bindu ${mood}`} width={size} height={size * 1.16} viewBox="0 0 120 140" aria-hidden="true">
      <path className="body" d="M60 6C45 34 20 62 20 92a40 40 0 0 0 80 0c0-30-25-58-40-86Z" />
      <path d="M36 82c-2 14 4 24 12 30" stroke="#eafffb" strokeWidth="5" strokeLinecap="round" fill="none" opacity=".55" />
      <g className="eyes"><circle cx="47" cy="78" r="5" /><circle cx="73" cy="78" r="5" /></g>
      <path d={mood === 'alert' ? 'M50 104q10-9 20 0' : 'M48 96q12 11 24 0'} stroke="#06222c" strokeWidth="4" fill="none" strokeLinecap="round" />
    </svg>
  )
}

export function ThemeSwitch() {
  const { theme, setTheme } = useApp()
  return (
    <div className="seg icons" role="group" aria-label="Theme">
      {[['light', 'sun'], ['system', 'monitor'], ['dark', 'moon']].map(([k, i]) => (
        <button key={k} className={theme === k ? 'on' : ''} onClick={() => setTheme(k)} title={`${k} theme`} aria-label={`${k} theme`}><Icon name={i} size={15} /></button>
      ))}
    </div>
  )
}

export function CountUp({ value, digits = 0, suffix = '', prefix = '' }) {
  const [shown, set] = useState(0)
  const from = useRef(0)
  useEffect(() => {
    const start = performance.now(), a = from.current
    let raf
    const tick = (now) => {
      const k = Math.min(1, (now - start) / 800)
      const v = a + (value - a) * (1 - (1 - k) ** 3)
      set(v); from.current = v
      if (k < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    const done = setTimeout(() => { set(value); from.current = value }, 900)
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

export function Stat({ label, value, note, tone = '', onClick, active }) {
  const Tag = onClick ? 'button' : 'div'
  return (
    <Tag className={`stat ${tone} ${active ? 'active' : ''}`} onClick={onClick}>
      <span className="stat-label">{label}</span>
      <span className="stat-value">{value}</span>
      {note && <span className="stat-note">{note}</span>}
    </Tag>
  )
}

export const Badge = ({ status }) => <span className={`badge s-${status}`}>{status}</span>
export const Loading = ({ error }) => (error ? <div className="empty error">{error}</div> : <div className="empty"><span className="spinner" /></div>)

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
export const kl = (litres) => (litres >= 1e6 ? `${(litres / 1e6).toFixed(2)} ML` : `${Math.round(litres / 1000).toLocaleString('en-IN')} kL`)
export const hhmm = (h) => `${String(Math.floor(h)).padStart(2, '0')}:${String(Math.round((h % 1) * 60)).padStart(2, '0')}`
export const when = (ts) => new Date(ts * 1000).toLocaleString('en-IN', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' })
export const ZONE_COLORS = ['#2f80ed', '#0fa3a3', '#8e6fd8', '#e0803c', '#c2548a', '#5a9e47', '#b59a1e', '#4d6fc4', '#c95f52', '#3f95b8']
