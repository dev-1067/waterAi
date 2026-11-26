// Bindu: JalRakshak's original mascot - a droplet-shaped guardian. Drawn
// from scratch as inline SVG (no stock character asset), used across the
// landing page and empty/loading states for a consistent, ownable brand
// identity instead of a generic icon.
export default function Mascot({ size = 120, mood = "calm", className = "" }) {
  const eyeY = mood === "alert" ? 46 : 44;
  return (
    <svg width={size} height={size} viewBox="0 0 120 140" className={className}>
      <defs>
        <linearGradient id="bindu-body" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#5fe6cf" />
          <stop offset="100%" stopColor="#0c8f7f" />
        </linearGradient>
      </defs>
      <path
        d="M60 6C45 34 20 62 20 92a40 40 0 0 0 80 0c0-30-25-58-40-86Z"
        fill="url(#bindu-body)"
        stroke="#0a5a53"
        strokeWidth="2"
      />
      {/* shine */}
      <path d="M38 70c-2 14 4 26 14 32" stroke="#eafffb" strokeWidth="4" strokeLinecap="round" fill="none" opacity="0.6" />
      {/* face */}
      <circle cx="46" cy={eyeY} r="4.2" fill="#06141f" />
      <circle cx="74" cy={eyeY} r="4.2" fill="#06141f" />
      {mood === "alert" ? (
        <path d="M50 70q10 10 20 0" stroke="#06141f" strokeWidth="3" fill="none" strokeLinecap="round" />
      ) : (
        <path d="M50 66q10 8 20 0" stroke="#06141f" strokeWidth="3" fill="none" strokeLinecap="round" />
      )}
      {/* shield badge */}
      <path
        d="M60 86l10 4v9c0 6-4.5 10-10 12-5.5-2-10-6-10-12v-9l10-4Z"
        fill="#eafffb"
        stroke="#0a5a53"
        strokeWidth="1.5"
      />
      <path d="m55.5 100.5 2.8 2.8 6-6" stroke="#0c8f7f" strokeWidth="2" fill="none" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
