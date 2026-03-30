import { SignIn } from "@clerk/nextjs"

export default function SignInPage() {
  return (
    <div style={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", background: "#0a0e1a" }}>
      <SignIn />
    </div>
  )
}
