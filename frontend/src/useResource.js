import { useEffect, useState } from 'react'

export function useResource(load, revision, interval = 0) {
  const [result, setResult] = useState(null)

  useEffect(() => {
    if (!load) return
    const controller = new AbortController()
    let busy = false

    async function fetchData() {
      if (busy) return
      busy = true
      try {
        const data = await load(controller.signal)
        if (!controller.signal.aborted) setResult({ load, revision, data })
      } catch (error) {
        if (!controller.signal.aborted) {
          setResult((previous) => ({
            load, revision, error,
            data: previous?.load === load && previous.revision === revision ? previous.data : null,
          }))
        }
      } finally {
        busy = false
      }
    }

    fetchData()
    const timer = interval ? window.setInterval(fetchData, interval) : null
    return () => {
      controller.abort()
      if (timer !== null) window.clearInterval(timer)
    }
  }, [load, revision, interval])

  if (!load) return { data: null, loading: false, error: null }
  if (result?.load !== load || result.revision !== revision) return { data: null, loading: true, error: null }
  return { data: result.data, loading: false, error: result.error }
}
