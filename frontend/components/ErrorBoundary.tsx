"use client"

import { Component, type ReactNode } from "react"

interface Props {
  children: ReactNode
  fallback?: ReactNode
}

interface State {
  hasError: boolean
  message: string
}

export default class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props)
    this.state = { hasError: false, message: "" }
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error.message }
  }

  componentDidCatch(error: Error) {
    console.error("[ErrorBoundary]", error)
  }

  render() {
    if (this.state.hasError) {
      return this.props.fallback ?? (
        <div style={{
          margin: "24px 32px",
          background: "#1a0000",
          border: "1px solid #7f1d1d",
          borderRadius: 10,
          padding: "20px 24px",
          color: "#fca5a5",
        }}>
          <p style={{ fontWeight: 600, marginBottom: 6 }}>Something went wrong</p>
          <p style={{ fontSize: 12, color: "#f87171" }}>{this.state.message}</p>
          <button
            onClick={() => this.setState({ hasError: false, message: "" })}
            style={{
              marginTop: 12,
              background: "#7f1d1d",
              color: "#fef2f2",
              border: "none",
              borderRadius: 6,
              padding: "6px 14px",
              cursor: "pointer",
              fontSize: 12,
            }}
          >
            Retry
          </button>
        </div>
      )
    }
    return this.props.children
  }
}
