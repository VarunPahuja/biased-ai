export default function RobloxAvatar({
  color,
  initial,
  size = 32,
}: {
  color: string;
  initial: string;
  size?: number;
}) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      aria-hidden="true"
      className="shrink-0"
      shapeRendering="crispEdges"
    >
      <rect x="2" y="2" width="28" height="28" rx="3" fill={color} />
      <rect x="2" y="2" width="28" height="7" fill="rgba(0,0,0,0.3)" />
      <text
        x="16"
        y="7.6"
        textAnchor="middle"
        fontFamily="'IBM Plex Mono', monospace"
        fontSize="6"
        fontWeight="700"
        fill="#ffffff"
      >
        {initial}
      </text>
      <rect x="8" y="13" width="5" height="5" fill="rgba(0,0,0,0.6)" />
      <rect x="19" y="13" width="5" height="5" fill="rgba(0,0,0,0.6)" />
      <rect x="10" y="23" width="12" height="3" fill="rgba(0,0,0,0.45)" />
    </svg>
  );
}