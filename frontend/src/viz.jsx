import { useMemo, useRef, useState } from 'react'
import { ZONE_COLORS, Icon } from './lib.jsx'

/* Net3 map: zones, loggers, district meters, valves to close, leaks, suspects and resident reports. */
export function NetworkMap({ topo, highlightZone, valves = [], leak, suspects = [], drops, loggers, onPick, selected,
                             pins = [], dry, risk, show = { zones: true, loggers: true, meters: false }, height = 440 }) {
  const [view, setView] = useState({ k: 1, x: 0, y: 0 })
  const drag = useRef(null)
  const geo = useMemo(() => {
    const xs = topo.nodes.map((n) => n.x), ys = topo.nodes.map((n) => n.y)
    const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys)
    const W = 1000, H = 640, pad = 30
    const pos = {}
    for (const n of topo.nodes) {
      pos[n.id] = [pad + ((n.x - minX) / (maxX - minX)) * (W - 2 * pad), H - pad - ((n.y - minY) / (maxY - minY)) * (H - 2 * pad)]
    }
    // A tap area never reaches past halfway to the next junction, so neighbours do not steal each other's clicks.
    const hit = {}
    for (const n of topo.nodes) {
      const near = Math.min(...topo.nodes.filter((m) => m.id !== n.id).map((m) => Math.hypot(pos[m.id][0] - pos[n.id][0], pos[m.id][1] - pos[n.id][1])))
      hit[n.id] = Math.max(4, Math.min(11, near / 2))
    }
    return { pos, hit, W, H }
  }, [topo])
  const valveSet = new Set(valves)
  const suspectSet = new Set(suspects)
  const dropOf = {}
  if (drops && loggers) loggers.forEach((id, i) => { dropOf[id] = drops[i] })

  const zoom = (f) => setView((v) => ({ k: Math.min(5, Math.max(1, v.k * f)), x: f < 1 && v.k * f <= 1 ? 0 : v.x * f, y: f < 1 && v.k * f <= 1 ? 0 : v.y * f }))
  return (
    <div className="map-wrap" style={{ height }}>
      <svg viewBox={`0 0 ${geo.W} ${geo.H}`} className="map"
           onPointerDown={(e) => { drag.current = [e.clientX, e.clientY] }}
           onPointerMove={(e) => {
             if (!drag.current || !e.buttons) return
             const r = e.currentTarget.getBoundingClientRect(), s = geo.W / r.width
             const dx = (e.clientX - drag.current[0]) * s, dy = (e.clientY - drag.current[1]) * s
             drag.current = [e.clientX, e.clientY]
             setView((v) => ({ ...v, x: v.x + dx, y: v.y + dy }))
           }}
           onPointerUp={() => { drag.current = null }}>
        <g transform={`translate(${geo.W / 2 + view.x} ${geo.H / 2 + view.y}) scale(${view.k}) translate(${-geo.W / 2} ${-geo.H / 2})`}>
          {highlightZone != null && topo.nodes.filter((n) => n.zone === highlightZone).map((n) => (
            <circle key={`h${n.id}`} cx={geo.pos[n.id][0]} cy={geo.pos[n.id][1]} r="24" className="halo" style={{ fill: ZONE_COLORS[highlightZone] }} />
          ))}
          {topo.links.map((l) => {
            const [x1, y1] = geo.pos[l.from], [x2, y2] = geo.pos[l.to]
            const closed = valveSet.has(l.id)
            const r = risk?.[l.id]
            return (
              <g key={l.id} onClick={onPick ? () => onPick({ kind: 'link', ...l }) : undefined} className={onPick ? 'pick' : ''}>
                {onPick && <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="transparent" strokeWidth="12" />}
                <line x1={x1} y1={y1} x2={x2} y2={y2} className={`pipe ${closed ? 'closed' : ''} ${selected === l.id ? 'sel' : ''}`}
                      style={r != null ? { stroke: r > 0.05 ? 'var(--bad)' : r > 0 ? 'var(--warn)' : 'var(--pipe)', strokeWidth: r > 0 ? 5 : 3 } : undefined} />
                {!closed && r == null && <line x1={x1} y1={y1} x2={x2} y2={y2} className="flow" />}
                {closed && <g transform={`translate(${(x1 + x2) / 2} ${(y1 + y2) / 2})`}><circle r="8" className="valve-dot" /><path d="M-3.5-3.5 3.5 3.5M3.5-3.5-3.5 3.5" className="valve-x" /></g>}
                {show.meters && l.meter && <rect x={(x1 + x2) / 2 - 5} y={(y1 + y2) / 2 - 5} width="10" height="10" rx="2" className="meter" />}
              </g>
            )
          })}
          {topo.nodes.map((n) => {
            const [x, y] = geo.pos[n.id]
            const color = dry?.[n.id] ? 'var(--bad)' : show.zones && n.zone >= 0 ? ZONE_COLORS[n.zone] : 'var(--node)'
            const d = dropOf[n.id]
            return (
              <g key={n.id} data-node={n.id} onClick={onPick ? () => onPick({ kind: 'node', ...n }) : undefined} className={onPick ? 'pick' : ''}>
                {onPick && <circle cx={x} cy={y} r={geo.hit[n.id]} fill="transparent" />}
                {d > 1 && <circle cx={x} cy={y} r={Math.min(30, 8 + d * 2.2)} className="drop-ring" />}
                {n.type === 'Junction'
                  ? <circle cx={x} cy={y} r={suspectSet.has(n.id) ? 8 : 5.5} fill={color} className={selected === n.id ? 'node sel' : 'node'} />
                  : <rect x={x - 8} y={y - 8} width="16" height="16" rx={n.type === 'Tank' ? 8 : 3} className="source" />}
                {show.loggers && n.sensor && <circle cx={x} cy={y} r="10" className="logger" />}
                {suspectSet.has(n.id) && <circle cx={x} cy={y} r="14" className="suspect" />}
                {leak === n.id && <g><circle cx={x} cy={y} r="10" className="leak-pulse" /><circle cx={x} cy={y} r="7" className="leak-core" /></g>}
                <title>{`${n.type} ${n.id}${n.zone >= 0 ? ` · zone ${n.zone + 1}` : ''}${d != null ? ` · pressure drop ${d} m` : ''}`}</title>
              </g>
            )
          })}
          {pins.map((p, i) => geo.pos[p.junction] && (
            <g key={`p${i}`} transform={`translate(${geo.pos[p.junction][0]} ${geo.pos[p.junction][1]})`} className={`pin-mark ${p.tone || ''}`}>
              <path d="M0 0C-4-8-11-12-11-19a11 11 0 0 1 22 0C11-12 4-8 0 0Z" /><circle cy="-19" r="4" /><title>{p.title}</title>
            </g>
          ))}
        </g>
      </svg>
      <div className="map-zoom">
        <button type="button" onClick={() => zoom(1.4)} aria-label="Zoom in">+</button>
        <button type="button" onClick={() => zoom(1 / 1.4)} aria-label="Zoom out">−</button>
        <button type="button" onClick={() => setView({ k: 1, x: 0, y: 0 })} aria-label="Reset view"><Icon name="refresh" size={13} /></button>
      </div>
    </div>
  )
}

/* Line / area chart. series: [{name, color, values, dash}] */
export function LineChart({ labels, series, max = 1, min = 0, height = 220, width = 700, threshold, format = (v) => v.toFixed(2), upto }) {
  const [hover, setHover] = useState(null)
  const W = width, H = height, L = 44, R = 12, T = 10, B = 26
  const x = (i) => L + (i / Math.max(1, labels.length - 1)) * (W - L - R)
  const y = (v) => T + (1 - (v - min) / (max - min || 1)) * (H - T - B)
  const last = upto == null ? labels.length : upto + 1
  return (
    <div className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} onMouseLeave={() => setHover(null)}
           onMouseMove={(e) => {
             const r = e.currentTarget.getBoundingClientRect()
             const i = Math.round(((e.clientX - r.left) / r.width * W - L) / (W - L - R) * (labels.length - 1))
             setHover(i >= 0 && i < last ? i : null)
           }}>
        {[0, .25, .5, .75, 1].map((f) => { const v = min + f * (max - min); return <g key={f}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} className="gridline" /><text x={L - 8} y={y(v) + 4} textAnchor="end">{format(v)}</text></g> })}
        {labels.map((l, i) => (labels.length < 14 || i % Math.ceil(labels.length / 10) === 0) && <text key={i} x={x(i)} y={H - 6} textAnchor="middle">{l}</text>)}
        {threshold != null && <line x1={L} x2={W - R} y1={y(threshold)} y2={y(threshold)} className="threshold" />}
        {series.map((s) => {
          const pts = s.values.slice(0, last).map((v, i) => `${x(i)},${y(v)}`)
          if (!pts.length) return null
          return (
            <g key={s.name}>
              {s.area && <polygon points={`${x(0)},${y(min)} ${pts.join(' ')} ${x(pts.length - 1)},${y(min)}`} fill={s.color} opacity=".12" />}
              <polyline points={pts.join(' ')} fill="none" stroke={s.color} strokeWidth="2.200" strokeDasharray={s.dash} strokeLinejoin="round" />
              {labels.length < 14 && s.values.slice(0, last).map((v, i) => <circle key={i} cx={x(i)} cy={y(v)} r="3" fill={s.color} />)}
            </g>
          )
        })}
        {hover != null && <line x1={x(hover)} x2={x(hover)} y1={T} y2={H - B} className="cursor" />}
      </svg>
      <div className="legend">
        {series.map((s) => <span key={s.name}><i style={{ background: s.color }} />{s.name}{hover != null && s.values[hover] != null ? `: ${format(s.values[hover])}` : ''}</span>)}
        {hover != null && <span className="muted">{labels[hover]}</span>}
      </div>
    </div>
  )
}

export function Bars({ items, max, format = (v) => v, color = 'var(--accent)' }) {
  const top = max ?? Math.max(1e-9, ...items.map((i) => i.value))
  return (
    <div className="bars">
      {items.map((i) => (
        <div className={`bar-row ${i.strong ? 'strong' : ''}`} key={i.label}>
          <span className="bar-label">{i.label}</span>
          <span className="bar-track"><span className="bar-fill" style={{ width: `${i.value > 0 ? Math.max(1, (i.value / top) * 100) : 0}%`, background: i.color || color }} /></span>
          <span className="bar-value">{format(i.value)}</span>
        </div>
      ))}
    </div>
  )
}

export function Columns({ items, height = 140, format = (v) => Math.round(v) }) {
  const top = Math.max(1, ...items.map((i) => i.value))
  return (
    <div className="columns" style={{ height }}>
      {items.map((i, k) => (
        <div className="column" key={k} title={`${i.label}: ${format(i.value)}`}>
          <span className="column-fill" style={{ height: `${(i.value / top) * 100}%`, animationDelay: `${k * 30}ms` }} />
          <span className="column-label">{i.label}</span>
        </div>
      ))}
    </div>
  )
}

/* Why the model decided: extra inflow of every zone at every check. */
export function Evidence({ timeline, upto, zone }) {
  const rows = timeline.map((t) => t.zone_excess)
  if (!rows[0]) return <p className="empty">This sensor layout has no district flow meters, so there is no water balance to show.</p>
  const top = Math.max(30, ...rows.flat())
  return (
    <div className="heat" role="table" aria-label="Unexplained inflow per zone over the day">
      {Array.from({ length: 10 }, (_, z) => (
        <div className={`heat-row ${zone === z ? 'hit' : ''}`} role="row" key={z}>
          <span role="rowheader">Z{z + 1}</span>
          {timeline.map((t, i) => {
            const v = upto == null || i <= upto ? t.zone_excess[z] : null
            return <i key={t.hour} role="cell" style={v == null ? undefined : { '--a': Math.max(0, Math.min(1, v / top)) }}
                      title={v == null ? '' : `Zone ${z + 1}, ${t.hour}:00 — ${v > 0 ? '+' : ''}${v} L/s`} />
          })}
        </div>
      ))}
      <div className="heat-row axis"><span />{timeline.map((t) => <b key={t.hour}>{t.hour}h</b>)}</div>
    </div>
  )
}
