import { NextResponse } from "next/server"
import type { NextRequest } from "next/server"

const isDemoMode = process.env.NEXT_PUBLIC_DEMO_MODE === "true"
const hasClerkKey = !!process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY &&
  !process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY.includes("placeholder")

// Only activate Clerk middleware when a real key is present and not in demo mode
let clerkMiddleware: ((req: NextRequest) => Response | void) | null = null

if (!isDemoMode && hasClerkKey) {
  // Dynamic import so the module only loads when actually needed
  const { clerkMiddleware: cm, createRouteMatcher } = require("@clerk/nextjs/server")
  const isPublicRoute = createRouteMatcher(["/sign-in(.*)", "/sign-up(.*)", "/api/health"])
  clerkMiddleware = cm((auth: { protect: () => void }, req: NextRequest) => {
    if (isPublicRoute(req)) return
    auth().protect()
  })
}

export default function middleware(req: NextRequest) {
  if (clerkMiddleware) return clerkMiddleware(req) as Response
  return NextResponse.next()
}

export const config = {
  matcher: [
    "/((?!_next|[^?]*\\.(?:html?|css|js(?!on)|jpe?g|webp|png|gif|svg|ttf|woff2?|ico|csv|docx?|xlsx?|zip|webmanifest)).*)",
    "/(api|trpc)(.*)",
  ],
}
