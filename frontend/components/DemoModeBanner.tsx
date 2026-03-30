"use client"

const isDemoMode = process.env.NEXT_PUBLIC_DEMO_MODE === "true"

export default function DemoModeBanner() {
  if (!isDemoMode) return null
  return (
    <div style={{
      background: "#78350f",
      color: "#fef3c7",
      fontSize: 12,
      fontWeight: 500,
      padding: "6px 20px",
      display: "flex",
      alignItems: "center",
      gap: 8,
      borderBottom: "1px solid #92400e",
    }}>
      <span>⚠</span>
      <span>Demo mode — authentication is disabled. Set <code style={{ fontFamily: "monospace", background: "#92400e", padding: "1px 4px", borderRadius: 3 }}>NEXT_PUBLIC_DEMO_MODE=false</code> and configure Clerk before going to production.</span>
    </div>
  )
}
