"use client"

import type { CSSProperties } from "react"
import { usePathname } from "next/navigation"

const isDemoMode = process.env.NEXT_PUBLIC_DEMO_MODE === "true"
const _hasRealClerkKey =
  !!process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY &&
  !process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY.includes("placeholder")
const _useClerk = !isDemoMode && _hasRealClerkKey

// Resolve Clerk components at module load — consistent across all renders
type ReactNode = { children?: React.ReactNode }
const ClerkComponents = _useClerk
  ? // eslint-disable-next-line @typescript-eslint/no-require-imports
    require("@clerk/nextjs")
  : {
      SignedIn: ({ children }: ReactNode) => children ?? null,
      SignedOut: () => null,
      SignInButton: () => null,
      UserButton: () => null,
    }

const { SignedIn, SignedOut, SignInButton, UserButton } = ClerkComponents

interface TopNavProps {
  title: string
}

const LINK_STYLE: CSSProperties = {
  color: "#94a3b8",
  textDecoration: "none",
  fontSize: 12,
  border: "1px solid #2a3f5f",
  padding: "4px 10px",
  borderRadius: 6,
}

export default function TopNav({ title }: TopNavProps) {
  const pathname = usePathname()
  const links = [
    { href: "/", label: "Overall Summary" },
    { href: "/sales", label: "Sales" },
    { href: "/marketing", label: "Marketing" },
    { href: "/products", label: "Products" },
  ]

  return (
    <header
      style={{
        background: "#0f1629",
        borderBottom: "1px solid #1e2d4a",
        padding: "16px 32px",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        gap: 12,
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 16, flexShrink: 0 }}>
        <h1 style={{ fontSize: 17, fontWeight: 700 }}>
          <span style={{ color: "#3b82f6" }}>Agentic</span> Analytics
        </h1>
        <span style={{ fontSize: 12, color: "#60a5fa" }}>{title}</span>
      </div>

      <nav style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
        {links.map((link) => {
          const active = pathname === link.href
          return (
            <a
              key={link.href}
              href={link.href}
              style={{
                ...LINK_STYLE,
                background: active ? "#3b82f6" : "#1e2d4a",
                borderColor: active ? "#3b82f6" : "#2a3f5f",
                color: active ? "#fff" : "#94a3b8",
              }}
            >
              {link.label}
            </a>
          )
        })}
      </nav>

      <div style={{ display: "flex", alignItems: "center", gap: 10, flexShrink: 0 }}>
        {isDemoMode ? (
          <span style={{ fontSize: 11, color: "#f59e0b", background: "#451a03", padding: "3px 8px", borderRadius: 10 }}>
            Demo
          </span>
        ) : (
          <>
            <SignedIn>
              <UserButton appearance={{ elements: { avatarBox: { width: 28, height: 28 } } }} />
            </SignedIn>
            <SignedOut>
              <SignInButton mode="modal">
                <button style={{
                  background: "#3b82f6",
                  color: "#fff",
                  border: "none",
                  borderRadius: 6,
                  padding: "5px 12px",
                  fontSize: 12,
                  cursor: "pointer",
                }}>
                  Sign in
                </button>
              </SignInButton>
            </SignedOut>
          </>
        )}
      </div>
    </header>
  )
}
