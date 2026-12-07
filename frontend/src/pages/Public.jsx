import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, Bindu, CountUp, Icon, ThemeSwitch, useApp, ZONE_COLORS } from '../lib.jsx'

const DEMOS = [['Admin', 'admin@jalrakshak.app'], ['Operator', 'operator@jalrakshak.app'], ['Viewer', 'viewer@jalrakshak.app']]
const DEMO_PASSWORD = 'Jal@2026Demo'

function useStats() {
  const [s, set] = useState(null)
  useEffect(() => { api('/public').then(set).catch(() => {}) }, [])
  return s
}

function HeroNetwork({ topo }) {
  if (!topo) return <div className="hero-net" />
  const xs = topo.nodes.map((n) => n[0]), ys = topo.nodes.map((n) => n[1])
  const mx = Math.min(...xs), Mx = Math.max(...xs), my = Math.min(...ys), My = Math.max(...ys)
  const p = (n) => [20 + ((n[0] - mx) / (Mx - mx)) * 560, 440 - ((n[1] - my) / (My - my)) * 420]
  const leak = p(topo.nodes[40])
  return (
    <svg className="hero-net" viewBox="0 0 600 460" role="img" aria-label="Water network with a detected leak">
      {topo.links.map(([a, b], i) => { const [x1, y1] = p(topo.nodes[a]), [x2, y2] = p(topo.nodes[b]); return <g key={i}><line x1={x1} y1={y1} x2={x2} y2={y2} className="h-pipe" /><line x1={x1} y1={y1} x2={x2} y2={y2} className="h-flow" /></g> })}
      {topo.nodes.map((n, i) => { const [x, y] = p(n); return <circle key={i} cx={x} cy={y} r="4" fill={n[2] >= 0 ? ZONE_COLORS[n[2]] : '#fff'} /> })}
      <circle cx={leak[0]} cy={leak[1]} r="9" className="leak-pulse" /><circle cx={leak[0]} cy={leak[1]} r="7" className="leak-core" />
    </svg>
  )
}

export function Landing() {
  const s = useStats()
  const { user } = useApp()
  const cta = user ? '/app' : '/login'
  const features = [
    ['pulse', 'Detects', 'A neural network reads pressure and district flow every two hours and raises an alarm only after two abnormal checks in a row.'],
    ['map', 'Locates', 'Ranks the zone and the five most likely junctions, with a confidence for each, on a live network map.'],
    ['valve', 'Plans the isolation', 'Compares closing the whole zone with closing only the pipes around the suspect, and shows who would lose water.'],
    ['shield', 'Keeps a human in charge', 'Nothing closes by itself. An operator approves, a crew is assigned and every step is logged.'],
    ['coins', 'Plans the sensor budget', 'Measured accuracy for five sensor layouts, so a utility can see what each extra meter buys.'],
    ['chip', 'Ready for a field node', 'A device API accepts sensor readings; a built-in virtual node shows the full path from reading to alarm.'],
  ]
  return (
    <div className="landing">
      <nav className="land-nav">
        <Link to="/" className="brand"><span className="logo"><Icon name="drop" /></span>JalRakshak AI</Link>
        <div className="land-links"><a href="#how">How it works</a><a href="#features">Features</a><a href="#proof">Results</a><a href="#arch">Architecture</a></div>
        <div className="land-actions"><ThemeSwitch /><Link className="btn primary" to={cta}>{user ? 'Open dashboard' : 'Sign in'}</Link></div>
      </nav>

      <section className="hero">
        <div className="hero-copy">
          <span className="eyebrow">AI for water management · TiH Physical AI Hackathon, IIT Bombay</span>
          <h1>Find the leak.<br />Close the right valves.<br /><em>Before it becomes a burst.</em></h1>
          <p>JalRakshak watches a city water network through a handful of sensors, tells the operator where water is escaping and what closing each valve would do.</p>
          <div className="hero-cta">
            <Link className="btn primary lg" to={cta}>Try the live demo <Icon name="arrow" /></Link>
            <a className="btn ghost lg" href="#how">See how it works</a>
          </div>
          <p className="fine">Runs on a hydraulic simulation of the EPANET Net3 benchmark network.</p>
        </div>
        <div className="hero-art">
          <HeroNetwork topo={s?.topology} />
          <div className="float f1"><span className="dot red" />Alarm confirmed<b>Zone isolated in 2 checks</b></div>
          <div className="float f2">Zone accuracy<b>{s ? `${(s.zone_top1 * 100).toFixed(1)}%` : '…'}</b></div>
          <div className="float f3"><Bindu size={54} /></div>
        </div>
      </section>

      <section id="proof" className="proof">
        {s && [[s.detect_accuracy * 100, '%', 'leak / no-leak accuracy per check'], [s.zone_top1 * 100, '%', 'right zone, first guess'],
          [s.zone_top2 * 100, '%', 'right zone in top two'], [s.days, '', 'simulated network days']].map(([v, suf, label]) => (
          <div key={label}><b><CountUp value={v} digits={suf ? 1 : 0} suffix={suf} /></b><span>{label}</span></div>
        ))}
        <p>Held-out simulated test days, {s?.loggers} pressure loggers and {s?.meters} flow meters. Not yet validated on a real pipeline.</p>
      </section>

      <section id="how" className="how">
        <h2>From a pressure reading to a closed valve</h2>
        <ol>
          {[['Sense', 'Pressure loggers and district meters report every two hours.'], ['Compare', 'Readings are compared with the expected day; city-wide demand swings are cancelled out.'],
            ['Decide', 'The network answers: is there a leak, which zone, which junctions.'], ['Plan', 'Each valve option is re-simulated for water saved and homes cut off.'], ['Act', 'An operator approves, a crew gets the message in English, Hindi or Marathi.']].map(([h, p], i) => (
            <li key={h} style={{ animationDelay: `${i * 90}ms` }}><span>{i + 1}</span><h3>{h}</h3><p>{p}</p></li>
          ))}
        </ol>
      </section>

      <section id="features" className="features">
        <h2>Built for the control room</h2>
        <div className="feature-grid">{features.map(([i, h, p]) => <article key={h}><span className="logo"><Icon name={i} /></span><h3>{h}</h3><p>{p}</p></article>)}</div>
      </section>

      <section id="arch" className="arch">
        <h2>Architecture</h2>
        <div className="arch-flow">
          {[['Field layer', 'Pressure loggers · district flow meters · valve actuators', 'Simulated today'], ['Gateway', 'POST /api/ingest with a device key', 'Virtual node'],
            ['Intelligence', 'Feature builder → multi-task neural network → isolation planner (EPANET)', 'Python · NumPy · WNTR'], ['Service', 'FastAPI · SQLite · roles and audit trail', 'Runs offline'], ['Control room', 'React dashboard · incidents · crew messages', 'Light and dark']].map(([h, p, tag], i) => (
            <div className="arch-box" key={h}><small>{String(i + 1).padStart(2, '0')}</small><h3>{h}</h3><p>{p}</p><span>{tag}</span></div>
          ))}
        </div>
      </section>

      <footer className="land-foot"><span>JalRakshak AI · Team HackBots</span><Link to={cta}>Open the demo</Link></footer>
    </div>
  )
}

export function Auth({ mode }) {
  const { signIn, toast } = useApp()
  const go = useNavigate()
  const s = useStats()
  const [f, set] = useState({ name: '', email: '', password: '' })
  const [show, setShow] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const register = mode === 'register'
  useEffect(() => { setError('') }, [mode])

  const submit = async (e, creds) => {
    e?.preventDefault()
    setError(''); setBusy(true)
    try {
      const u = await signIn(register && !creds ? '/auth/register' : '/auth/login', creds || f)
      toast(`Welcome, ${u.name}`)
      go('/app')
    } catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  const input = (key, label, type, icon, auto) => (
    <label className="field"><span>{label}</span>
      <span className="input"><Icon name={icon} />
        <input type={key === 'password' && show ? 'text' : type} value={f[key]} autoComplete={auto} required onChange={(e) => set({ ...f, [key]: e.target.value })} placeholder={key === 'email' ? 'you@utility.in' : ''} />
        {key === 'password' && <button type="button" onClick={() => setShow(!show)} aria-label="Show password"><Icon name="eye" /></button>}
      </span>
    </label>
  )
  return (
    <div className="auth">
      <aside className="auth-art">
        <Link to="/" className="brand"><span className="logo"><Icon name="drop" /></span>JalRakshak AI</Link>
        <HeroNetwork topo={s?.topology} />
        <div className="auth-cards">
          <div className="float a1"><span className="dot green" />Valves closed<b>Crew B on the way</b></div>
          <div className="float a2">Right zone, first guess<b>{s ? `${(s.zone_top1 * 100).toFixed(1)}%` : '…'}</b>
            <svg viewBox="0 0 200 44"><path className="spark" d="M0 36 C30 34 45 28 65 30 S100 14 130 18 S170 8 200 6" /></svg></div>
          <div className="float a3"><span className="ring" />Next sensor check<b>in 2 hours</b></div>
        </div>
        <div className="auth-tag">
          <h2>Every drop,<br />accounted for.</h2>
          <ul><li><Icon name="check" size={15} />Alarms confirmed twice before they reach you</li><li><Icon name="check" size={15} />Valve plans that show who loses water</li><li><Icon name="check" size={15} />A full record of every decision</li></ul>
        </div>
      </aside>
      <main className="auth-form">
        <div className="auth-top"><ThemeSwitch /></div>
        <form onSubmit={submit} key={mode}>
          <Bindu size={74} mood={error ? 'alert' : 'calm'} />
          <h1>{register ? 'Create your account' : 'Welcome back'}</h1>
          <p>{register ? 'New accounts start with the operator role.' : 'Sign in to watch the network.'}</p>
          {register && input('name', 'Full name', 'text', 'user', 'name')}
          {input('email', 'Email address', 'email', 'mail', 'email')}
          {input('password', 'Password', 'password', 'lock', register ? 'new-password' : 'current-password')}
          {register && <small className="hint">8 or more characters, with letters and numbers.</small>}
          {error && <div className="form-error" role="alert">{error}</div>}
          <button className="btn primary lg wide" disabled={busy}>{busy ? <span className="spinner" /> : <>{register ? 'Create account' : 'Sign in'} <Icon name="arrow" /></>}</button>
          {!register && <>
            <div className="or"><span>or try a demo account</span></div>
            <div className="demo-row">{DEMOS.map(([label, email]) => <button type="button" className="btn ghost" key={label} disabled={busy} onClick={() => submit(null, { email, password: DEMO_PASSWORD })}>{label}</button>)}</div>
          </>}
          <p className="switch">{register ? <>Already registered? <Link to="/login">Sign in</Link></> : <>No account? <Link to="/register">Create one</Link></>}</p>
        </form>
      </main>
    </div>
  )
}
