"use client"

import { useCallback } from "react"

const _isDemoMode = process.env.NEXT_PUBLIC_DEMO_MODE === "true"
const _hasRealClerkKey =
  !!process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY &&
  !process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY.includes("placeholder")

// Resolve the useAuth hook at module load time so it's consistent across renders
// (satisfies React rules of hooks — never conditionally called at runtime).
const _useAuth: () => { getToken: () => Promise<string | null> } =
  !_isDemoMode && _hasRealClerkKey
    ? // eslint-disable-next-line @typescript-eslint/no-require-imports
      require("@clerk/nextjs").useAuth
    : () => ({ getToken: async () => null })

/**
 * Returns a fetch-compatible function that automatically injects a Clerk JWT
 * Authorization header. In demo mode (or without a real Clerk key) it behaves
 * identically to plain `fetch`.
 */
export function useAuthedFetch() {
  const { getToken } = _useAuth()

  return useCallback(
    async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
      const token = await getToken()
      if (!token) return fetch(input, init)
      const headers = new Headers(init?.headers)
      headers.set("Authorization", `Bearer ${token}`)
      return fetch(input, { ...init, headers })
    },
    [getToken]
  )
}
