import type { CSSProperties } from "react"

interface SkeletonProps {
  width?: string | number
  height?: string | number
  borderRadius?: number
  style?: CSSProperties
}

export default function Skeleton({ width = "100%", height = 16, borderRadius = 6, style }: SkeletonProps) {
  return (
    <div
      style={{
        width,
        height,
        borderRadius,
        background: "linear-gradient(90deg, #1e2d4a 25%, #253654 50%, #1e2d4a 75%)",
        backgroundSize: "200% 100%",
        animation: "shimmer 1.4s infinite",
        ...style,
      }}
    />
  )
}

export function SkeletonRow({ cols = 4 }: { cols?: number }) {
  return (
    <div style={{ display: "grid", gridTemplateColumns: `repeat(${cols}, 1fr)`, gap: 16 }}>
      {Array.from({ length: cols }).map((_, i) => (
        <div key={i} style={{ background: "#0f1629", border: "1px solid #1e2d4a", borderRadius: 12, padding: 18 }}>
          <Skeleton width="40%" height={10} style={{ marginBottom: 12 }} />
          <Skeleton width="65%" height={28} style={{ marginBottom: 8 }} />
          <Skeleton width="30%" height={10} />
        </div>
      ))}
    </div>
  )
}
