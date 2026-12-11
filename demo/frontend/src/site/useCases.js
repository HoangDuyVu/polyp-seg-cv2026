import { useEffect, useState } from 'react'
import { getSamples, predict } from '../api.js'

// Loads the 12 exported cases once: sample list plus the predictions of the four models
// (real checkpoints, exported by demo/tools/export_static.py).
let cache = null
function loadAll() {
  if (!cache) {
    cache = getSamples().then(async (samples) => {
      const results = await Promise.all(samples.map((s) => predict({ sampleId: s.id }, ['pranet', 'polyp-pvt', 'pvt-pranet', 'scope'])))
      return samples.map((sample, i) => ({ sample, result: results[i] }))
    })
    cache.catch(() => { cache = null })
  }
  return cache
}

export function useCases() {
  const [state, setState] = useState({ cases: null, error: null })
  useEffect(() => {
    let alive = true
    loadAll().then(
      (cases) => alive && setState({ cases, error: null }),
      (error) => alive && setState({ cases: null, error }),
    )
    return () => { alive = false }
  }, [])
  return state
}

export const blockOf = (result, model) => result.results.find((r) => r.model === model) || null
export const diceOf = (result, model, stage = 'c3') => blockOf(result, model)?.stages[stage]?.dice ?? null
export const imageOf = (sample) => ({ url: sample.image_url, width: sample.width, height: sample.height, alt: sample.note_en })
export const caseName = (sample) => sample.note_en.split(' (')[0]
