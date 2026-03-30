import type { Metadata } from "next"
import DemoModeBanner from "@/components/DemoModeBanner"
import "./globals.css"

export const metadata: Metadata = {
  title: "Ecommerce Agentic Analytics",
  description: "Real-time ecommerce analytics powered by AG-UI, Paperclip & OpenClaw",
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <DemoModeBanner />
        {children}
      </body>
    </html>
  )
}
