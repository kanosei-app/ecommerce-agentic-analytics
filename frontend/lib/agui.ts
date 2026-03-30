"use client"

import { useCallback, useRef, useState } from "react"
import { useAuthedFetch } from "./authedFetch"
import type { AGUIEvent, ActiveToolCall, AgentRunState, AgentRunStatus } from "./types"

const BACKEND = "/api/agents"

function makeInput(agentId: string) {
  return {
    threadId: `thread-${agentId}`,
    runId: crypto.randomUUID(),
    messages: [],
    tools: [],
    state: null,
    forwardedProps: {},
  }
}

async function* parseSSEStream(response: Response): AsyncGenerator<AGUIEvent> {
  const reader = response.body!.getReader()
  const decoder = new TextDecoder()
  let buffer = ""

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split("\n")
    buffer = lines.pop() ?? ""
    for (const line of lines) {
      if (!line.startsWith("data: ")) continue
      try {
        yield JSON.parse(line.slice(6)) as AGUIEvent
      } catch {
        // skip malformed
      }
    }
  }
}

export function useAGUIAgent<TState>(agentName: string) {
  const [state, setState] = useState<TState | null>(null)
  const [run, setRun] = useState<AgentRunState>({
    status: "idle",
    toolCalls: [],
    message: "",
    runCount: 0,
    lastRunAt: null,
    events: [],
  })

  // Keep latest message in a ref so the SSE loop can append to it
  const messageRef = useRef("")
  const abortRef = useRef<AbortController | null>(null)
  const authedFetch = useAuthedFetch()

  const trigger = useCallback(async () => {
    abortRef.current?.abort()
    const abort = new AbortController()
    abortRef.current = abort

    messageRef.current = ""

    setRun((prev) => ({
      ...prev,
      status: "running" as AgentRunStatus,
      toolCalls: [],
      message: "",
      events: [],
    }))

    try {
      const response = await authedFetch(`${BACKEND}/${agentName}`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
        body: JSON.stringify(makeInput(agentName)),
        signal: abort.signal,
      })

      if (!response.ok) throw new Error(`HTTP ${response.status}`)

      for await (const event of parseSSEStream(response)) {
        if (abort.signal.aborted) break

        // Accumulate events (keep last 100)
        setRun((prev) => ({
          ...prev,
          events: [...prev.events.slice(-99), event],
        }))

        switch (event.type) {
          case "STATE_SNAPSHOT": {
            const snap = (event as unknown as { snapshot: TState }).snapshot
            setState(snap)
            break
          }

          case "TOOL_CALL_START": {
            const e = event as unknown as { toolCallId: string; toolCallName: string }
            setRun((prev) => ({
              ...prev,
              toolCalls: [
                ...prev.toolCalls,
                { id: e.toolCallId, name: e.toolCallName, args: "", status: "running" },
              ],
            }))
            break
          }

          case "TOOL_CALL_ARGS": {
            const e = event as unknown as { toolCallId: string; delta: string }
            setRun((prev) => ({
              ...prev,
              toolCalls: prev.toolCalls.map((tc) =>
                tc.id === e.toolCallId ? { ...tc, args: tc.args + e.delta } : tc
              ),
            }))
            break
          }

          case "TOOL_CALL_END": {
            const e = event as unknown as { toolCallId: string }
            setRun((prev) => ({
              ...prev,
              toolCalls: prev.toolCalls.map((tc) =>
                tc.id === e.toolCallId ? { ...tc, status: "done" } : tc
              ),
            }))
            break
          }

          case "TEXT_MESSAGE_CONTENT": {
            const e = event as unknown as { delta: string }
            messageRef.current += e.delta
            const snap = messageRef.current
            setRun((prev) => ({ ...prev, message: snap }))
            break
          }

          case "RUN_FINISHED": {
            setRun((prev) => ({
              ...prev,
              status: "done",
              runCount: prev.runCount + 1,
              lastRunAt: new Date(),
            }))
            break
          }

          case "RUN_ERROR": {
            const e = event as unknown as { message: string }
            console.error(`[agui:${agentName}] error:`, e.message)
            setRun((prev) => ({ ...prev, status: "error" }))
            break
          }
        }
      }
    } catch (err: unknown) {
      if (err instanceof Error && err.name === "AbortError") return
      console.error(`[agui:${agentName}]`, err)
      setRun((prev) => ({ ...prev, status: "error" }))
    }
  }, [agentName, authedFetch])

  return { state, run, trigger }
}
