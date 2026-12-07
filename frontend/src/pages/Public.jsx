import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, CountUp, Icon, Logo, ThemeSwitch, useApp, ZONE_COLORS } from '../lib.jsx'

const DEMOS = [['Admin', 'admin@jalrakshak.app', 'everything'], ['Operator', 'operator@jalrakshak.app', 'runs incidents'], ['Viewer', 'viewer@jalrakshak.app', 'looks only']]
const DEMO_PASSWORD = 'Jal@2026Demo'

function useStats() {
  const [s, set] = useState(null)
  useEffect(() => { api('/public').then(set).catch(() => {}) }, [])
  return s
}

/* Sections slide in the first time they are scrolled into view. */
function useReveal(ready) {
  const root = useRef(null)
  useEffect(() => {
    const nodes = root.current?.querySelectorAll('.reveal') || []
    const seen = new IntersectionObserver((entries) => entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add('in'); seen.unobserve(e.target) } }), { threshold: 0.12 })
    nodes.forEach((n) => seen.observe(n))
    return () => seen.disconnect()
  }, [ready])
  return root
}

/* The real Net3 layout, drawn like an engineering chart with water moving through it. */
function Chart({ topo }) {
  if (!topo) return <div className="chart-art" />
  const xs = topo.nodes.map((n) => n[0]), ys = topo.nodes.map((n) => n[1])
  const mx = Math.min(...xs), Mx = Math.max(...xs), my = Math.min(...ys), My = Math.max(...ys)
  const p = (n) => [20 + ((n[0] - mx) / (Mx - mx)) * 560, 440 - ((n[1] - my) / (My - my)) * 420]
  const hit = topo.nodes.find((n) => n[2] === 6) || topo.nodes[40]
  const leak = p(hit)
  return (
    <svg className="chart-art" viewBox="0 0 600 460" role="img" aria-label="Water network with a detected leak">
      <g className="art-grid">{Array.from({ length: 11 }, (_, i) => <path key={i} d={`M${i * 60} 0V460M0 ${i * 46}H600`} />)}</g>
      {topo.links.map(([a, b], i) => { const [x1, y1] = p(topo.nodes[a]), [x2, y2] = p(topo.nodes[b]); return <g key={i}><line x1={x1} y1={y1} x2={x2} y2={y2} className="art-pipe" /><line x1={x1} y1={y1} x2={x2} y2={y2} className="art-flow" /></g> })}
      {topo.nodes.filter((n) => n[2] === hit[2]).map((n) => { const [x, y] = p(n); return <circle key={n[3]} cx={x} cy={y} r="18" className="art-zone" /> })}
      {topo.nodes.map((n) => { const [x, y] = p(n); return <circle key={n[3]} cx={x} cy={y} r="3.800" fill={n[2] >= 0 ? ZONE_COLORS[n[2]] : 'var(--accent)'} /> })}
      <circle cx={leak[0]} cy={leak[1]} r="9" className="leak-pulse" /><circle cx={leak[0]} cy={leak[1]} r="6" className="leak-core" />
      <g className="art-call" transform={`translate(${Math.min(leak[0] + 26, 410)} ${Math.max(leak[1] - 70, 18)})`}>
        <rect width="170" height="48" rx="6" /><text x="12" y="20" className="b">Alarm confirmed</text><text x="12" y="37">Zone {hit[2] + 1} · close boundary valves</text>
      </g>
    </svg>
  )
}

export function Landing() {
  const s = useStats()
  const { user } = useApp()
  const root = useReveal(!!s)
  const cta = user ? '/app' : '/login'
  const features = [
    ['pulse', 'Detects', 'A neural network reads pressure and district flow every two hours and confirms with a second check before raising an alarm.'],
    ['map', 'Locates', 'Ranks the zone and the five most likely junctions, and shows the water balance that led there.'],
    ['valve', 'Plans the isolation', 'Re-simulates each valve option: water saved, junctions cut off, share of demand lost.'],
    ['truck', 'Dispatches', 'A board moves each job from approval to repair and suggests the least busy, nearest crew.'],
    ['chat', 'Listens to residents', 'A public page in English, Hindi and Marathi. Reports are matched to alarms, and the unexplained ones are flagged.'],
    ['shield', 'Finds weak points', 'Shows which single pipes would cut people off if they failed, before they do.'],
  ]
  return (
    <div className="landing" ref={root}>
      <nav className="public-nav">
        <Link to="/" className="brand"><Logo />JalRakshak AI</Link>
        <div className="land-links"><a href="#how">How it works</a><a href="#features">Features</a><a href="#proof">Results</a><a href="#arch">Architecture</a></div>
        <div className="land-actions"><ThemeSwitch /><Link className="btn" to="/report">Report a leak</Link><Link className="btn primary" to={cta}>{user ? 'Open dashboard' : 'Sign in'}</Link></div>
      </nav>

      <section className="hero">
        <div className="hero-copy">
          <span className="eyebrow"><i />AI for water management · TiH Physical AI Hackathon, IIT Bombay</span>
          <h1>Find the leak.<br />Close the right valves.<br /><em>Before it becomes a burst.</em></h1>
          <p>JalRakshak watches a city water network through a handful of sensors, tells the operator where water is escaping and what closing each valve would do.</p>
          <div className="hero-cta">
            <Link className="btn primary lg" to={cta}>Try the live demo <Icon name="arrow" /></Link>
            <a className="btn lg" href="#how">See how it works</a>
          </div>
          <p className="fine">Runs on a hydraulic simulation of the EPANET Net3 benchmark network.</p>
        </div>
        <div className="stage">
          <Chart topo={s?.topology} />
          <div className="stage-cards" aria-hidden="true">
            <div className="fcard"><small>Isolation plan</small>Close the zone boundary valves.<br /><span className="wait">Waits for operator approval</span></div>
            <div className="fcard"><small>Resident report</small>सड़क पर पानी बह रहा है<br /><span>Linked to the alarm</span></div>
          </div>
        </div>
      </section>

      <div className="marquee" aria-hidden="true">
        <div>{[0, 1].map((k) => <span key={k}>Pressure sensing ✦ District metering ✦ Zone water balance ✦ Leak location ✦ Valve isolation ✦ Crew dispatch ✦ Resident reports ✦ Pipe-risk map ✦ English · हिन्दी · मराठी ✦</span>)}</div>
      </div>

      <section id="proof" className="proof">
        {s && [[s.detect_accuracy * 100, '%', 'leak / no-leak accuracy per check'], [s.zone_top1 * 100, '%', 'right zone, first guess'],
          [s.events_caught * 100, '%', 'leak events caught'], [s.days, '', 'simulated network days']].map(([v, suf, label]) => (
          <div key={label}><b><CountUp value={v} digits={suf ? 1 : 0} suffix={suf} /></b><span>{label}</span></div>
        ))}
        <p>Held-out simulated test days, {s?.loggers} pressure loggers and {s?.meters} flow meters. Not yet validated on a real pipeline.</p>
      </section>

      <section id="how" className="how">
        <span className="kicker">How it works</span>
        <h2>From a pressure reading to a repaired pipe</h2>
        <ol>
          {[['Sense', 'Pressure loggers and district meters report every two hours.'], ['Compare', 'Readings are compared with the expected day; city-wide demand swings are cancelled out.'],
            ['Decide', 'The network answers: is there a leak, which zone, which junctions.'], ['Plan', 'Each valve option is re-simulated for water saved and homes cut off.'], ['Act', 'An operator approves, a crew is dispatched and residents can see the status.']].map(([h, p], i) => (
              <li key={h} className="reveal spot tilt" style={{ transitionDelay: `${i * 80}ms` }}><span>0{i + 1}</span><h3>{h}</h3><p>{p}</p></li>
          ))}
        </ol>
      </section>

      <section id="features" className="features">
        <span className="kicker">Features</span>
        <h2>Built for the control room and the street</h2>
        <div className="feature-grid">{features.map(([i, h, p], k) => <article key={h} className="reveal spot tilt" style={{ transitionDelay: `${(k % 3) * 80}ms` }}><span className="feature-icon"><Icon name={i} size={20} /></span><h3>{h}</h3><p>{p}</p></article>)}</div>
      </section>

      <section id="arch" className="arch">
        <span className="kicker">Architecture</span>
        <h2>From the field to the people</h2>
        <div className="arch-flow">
          {[['Field layer', 'Pressure loggers · district flow meters · valve crews', 'Simulated today'], ['Gateway', 'POST /api/ingest with a device key', 'Virtual node'],
            ['Intelligence', 'Water-balance features → temporal neural network → isolation planner (EPANET)', 'Python · NumPy · WNTR'], ['Service', 'FastAPI · SQLite with migrations · roles and audit trail', 'Runs offline'], ['People', 'Control room · dispatch board · public report page', 'Three languages']].map(([h, p, tag], i) => (
              <div className="arch-box reveal spot" key={h} style={{ transitionDelay: `${i * 80}ms` }}><small>0{i + 1}</small><h3>{h}</h3><p>{p}</p><span>{tag}</span></div>
          ))}
        </div>
      </section>

      <section className="band reveal">
        <div><h2>See a leak found and isolated.</h2><p>Run a drill on the simulated network. No setup needed.</p></div>
        <Link className="btn lg" to={cta}>Open the demo <Icon name="arrow" /></Link>
      </section>

      <footer className="land-foot"><span>JalRakshak AI · Team HackBots</span><Link to="/report">For residents: report a problem</Link></footer>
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
  const input = (key, label, type, auto) => (
    <label className="field"><span>{label}</span>
      <span className="input">
        <input type={key === 'password' && show ? 'text' : type} value={f[key]} autoComplete={auto} required onChange={(e) => set({ ...f, [key]: e.target.value })} placeholder={key === 'email' ? 'you@utility.in' : ''} />
        {key === 'password' && <button type="button" onClick={() => setShow(!show)} aria-label="Show password"><Icon name="eye" /></button>}
      </span>
    </label>
  )
  return (
    <div className="auth">
      <aside className="auth-art">
        <Link to="/" className="brand"><Logo />JalRakshak AI</Link>
        <Chart topo={s?.topology} />
        <div className="auth-tag">
          <h2>Every drop, accounted for.</h2>
          <div className="auth-stats">
            <div><b>{s ? `${(s.detect_accuracy * 100).toFixed(1)}%` : '…'}</b><span>leak or no leak</span></div>
            <div><b>{s ? `${(s.zone_top1 * 100).toFixed(1)}%` : '…'}</b><span>right zone</span></div>
            <div><b>{s ? s.loggers + s.meters : '…'}</b><span>sensors watching</span></div>
          </div>
          <p>Scores are from simulated test days.</p>
        </div>
      </aside>
      <main className="auth-form">
        <div className="auth-top"><ThemeSwitch /></div>
        <form onSubmit={submit} key={mode}>
          <h1>{register ? 'Create your account' : 'Welcome back'}</h1>
          <p>{register ? 'New accounts start with the operator role.' : 'Sign in to the control room.'}</p>
          {register && input('name', 'Full name', 'text', 'name')}
          {input('email', 'Email address', 'email', 'email')}
          {input('password', 'Password', 'password', register ? 'new-password' : 'current-password')}
          {register && <small className="hint">8 or more characters, with letters and numbers.</small>}
          {error && <div className="form-error" role="alert">{error}</div>}
          <button className="btn primary lg wide" disabled={busy}>{busy ? <span className="spinner" /> : <>{register ? 'Create account' : 'Sign in'} <Icon name="arrow" /></>}</button>
          {!register && <>
            <div className="or"><span>or enter a demo account</span></div>
            <div className="demo-row">{DEMOS.map(([label, email, what]) => <button type="button" key={label} disabled={busy} onClick={() => submit(null, { email, password: DEMO_PASSWORD })} aria-label={label}><b>{label}</b><small>{what}</small></button>)}</div>
          </>}
          <p className="switch">{register ? <>Already registered? <Link to="/login">Sign in</Link></> : <>No account? <Link to="/register">Create one</Link></>}</p>
        </form>
      </main>
    </div>
  )
}
