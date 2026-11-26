const ZONE_COLORS = [
  "#2fd0b8", "#ff9f1c", "#5fe6cf", "#ff8a7a", "#14b39c",
  "#ffc24b", "#0c8f7f", "#e5402a", "#9bf5e4", "#28577e",
];

export default function NetworkMap({ topology, highlightZone = null, highlightPipes = [], leakJunction = null }) {
  if (!topology) return null;
  const xs = topology.nodes.map((n) => n.x);
  const ys = topology.nodes.map((n) => n.y);
  const minX = Math.min(...xs), maxX = Math.max(...xs);
  const minY = Math.min(...ys), maxY = Math.max(...ys);
  const pad = 3;
  const vb = `${minX - pad} ${minY - pad} ${maxX - minX + pad * 2} ${maxY - minY + pad * 2}`;

  const nodeById = Object.fromEntries(topology.nodes.map((n) => [n.id, n]));
  const highlightSet = new Set(highlightPipes);

  return (
    <svg viewBox={vb} className="h-full w-full" style={{ transform: "scaleY(-1)" }}>
      {topology.links.map((link) => {
        const a = nodeById[link.from];
        const b = nodeById[link.to];
        if (!a || !b) return null;
        const isHighlighted = highlightSet.has(link.id);
        return (
          <line
            key={link.id}
            x1={a.x}
            y1={a.y}
            x2={b.x}
            y2={b.y}
            stroke={isHighlighted ? "#ff5c45" : "var(--border-subtle)"}
            strokeWidth={isHighlighted ? 0.35 : 0.15}
            className={isHighlighted ? "pipe-flow" : ""}
          />
        );
      })}
      {topology.nodes.map((n) => {
        const isLeak = n.id === leakJunction;
        const isHighlightZone = highlightZone !== null && n.zone === highlightZone;
        let fill = n.zone != null ? ZONE_COLORS[n.zone % ZONE_COLORS.length] : "#9fc3c8";
        let r = n.is_sensor ? 0.6 : 0.3;
        if (n.type !== "Junction") {
          fill = "#123049";
          r = 0.9;
        }
        return (
          <g key={n.id}>
            {isHighlightZone && <circle cx={n.x} cy={n.y} r={1.1} fill="none" stroke="#ff9f1c" strokeWidth={0.15} />}
            <circle
              cx={n.x}
              cy={n.y}
              r={isLeak ? 1.0 : r}
              fill={isLeak ? "#ff5c45" : fill}
              stroke={n.is_sensor ? "#06141f" : "none"}
              strokeWidth={n.is_sensor ? 0.08 : 0}
            />
          </g>
        );
      })}
    </svg>
  );
}
