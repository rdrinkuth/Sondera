import { useCallback, useEffect, useState } from 'react'

import { Button } from '@/components/ui/button'
import { ApiError, getHealth } from '@/lib/api'

type BackendStatus = 'checking' | 'ok' | 'db-down' | 'unreachable'

const LABELS: Record<BackendStatus, string> = {
  checking: 'Checking…',
  ok: 'Backend: ok',
  'db-down': 'Backend is up, database is unreachable',
  unreachable: 'Backend unreachable',
}

const DOT: Record<BackendStatus, string> = {
  checking: 'bg-muted-foreground',
  ok: 'bg-emerald-500',
  'db-down': 'bg-amber-500',
  unreachable: 'bg-red-500',
}

export default function App() {
  const [status, setStatus] = useState<BackendStatus>('checking')

  // Asks the backend and records the answer. Callers set 'checking' first if needed.
  const check = useCallback((signal?: AbortSignal) => {
    getHealth(signal)
      .then(() => setStatus('ok'))
      .catch((err: unknown) => {
        if (signal?.aborted) return
        // /health answers 503 when the server is up but the database isn't.
        setStatus(err instanceof ApiError && err.status === 503 ? 'db-down' : 'unreachable')
      })
  }, [])

  useEffect(() => {
    // Abort if the component unmounts mid-request (React StrictMode does this in dev).
    const controller = new AbortController()
    check(controller.signal)
    return () => controller.abort()
  }, [check])

  return (
    <main className="mx-auto flex min-h-svh max-w-xl flex-col justify-center gap-6 px-4">
      <div>
        <h1 className="text-4xl font-semibold tracking-tight">Sondera</h1>
        <p className="mt-2 text-muted-foreground">
          Reflect on what you watch and read, then act on it.
        </p>
      </div>

      <div className="flex items-center gap-3 rounded-lg border p-4" role="status" aria-live="polite">
        <span className={`size-2.5 rounded-full ${DOT[status]}`} aria-hidden />
        <span className="flex-1 text-sm">{LABELS[status]}</span>
        <Button variant="outline" size="sm" onClick={() => {
            setStatus('checking')
            check()
          }} disabled={status === 'checking'}>
          Check again
        </Button>
      </div>
    </main>
  )
}
