import { useState } from 'react'
import { runSimulator } from '../services/api'

export default function SimulatorPanel({
  astronautList,
  onGenerated,
}) {
  const [form, setForm] = useState({
    astronaut_id: '',
    scenario: 'normal',
    count: 21,
    spacing_hours: 24,
  })
  const [status, setStatus] = useState(null)
  const [submitting, setSubmitting] = useState(false)

  const handleSubmit = async (event) => {
    event.preventDefault()
    setSubmitting(true)
    setStatus(null)

    try {
      const result = await runSimulator({
        astronaut_id: form.astronaut_id,
        scenario: form.scenario,
        count: Number(form.count),
        spacing_hours: Number(form.spacing_hours),
      })
      setStatus({
        type: 'success',
        message: `Generated ${result.count} simulated readings (${
          result.intelligence_sync
        }).`,
      })
      onGenerated?.()
    } catch (error) {
      setStatus({ type: 'error', message: error.message })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="bg-slate-900 border border-slate-800 p-6 rounded-lg max-w-xl text-slate-100 font-sans">
      <h2 className="text-lg font-bold mb-2">
        Simulate telemetry history
      </h2>
      <p className="text-sm text-slate-400 mb-4">
        Generate backdated readings to exercise baselines, anomaly
        detection and alerting. Simulated data is not for clinical use.
      </p>

      {status && (
        <div
          className={`p-3 mb-4 rounded text-sm ${
            status.type === 'success'
              ? 'bg-emerald-950 text-emerald-400'
              : 'bg-rose-950 text-rose-400'
          }`}
        >
          {status.message}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="block text-xs font-mono uppercase text-slate-400 mb-1">
            Astronaut
          </label>
          <select
            className="w-full bg-slate-950 border border-slate-800 rounded p-2 text-sm"
            value={form.astronaut_id}
            onChange={(event) =>
              setForm({ ...form, astronaut_id: event.target.value })
            }
            required
          >
            <option value="">-- Choose Astronaut --</option>
            {astronautList?.map((astronaut) => (
              <option
                key={astronaut.id}
                value={astronaut.id}
              >
                {astronaut.name}
              </option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-mono uppercase text-slate-400 mb-1">
              Scenario
            </label>
            <select
              className="w-full bg-slate-950 border border-slate-800 rounded p-2 text-sm"
              value={form.scenario}
              onChange={(event) =>
                setForm({ ...form, scenario: event.target.value })
              }
            >
              <option value="normal">Stable baseline</option>
              <option value="physiological_strain">
                Physiological strain
              </option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-mono uppercase text-slate-400 mb-1">
              Readings
            </label>
            <input
              type="number"
              min="1"
              max="120"
              className="w-full bg-slate-950 border border-slate-800 rounded p-2 text-sm font-mono"
              value={form.count}
              onChange={(event) =>
                setForm({ ...form, count: event.target.value })
              }
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-mono uppercase text-slate-400 mb-1">
            Hours between readings
          </label>
          <input
            type="number"
            min="1"
            max="168"
            className="w-full bg-slate-950 border border-slate-800 rounded p-2 text-sm font-mono"
            value={form.spacing_hours}
            onChange={(event) =>
              setForm({
                ...form,
                spacing_hours: event.target.value,
              })
            }
          />
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="w-full py-2 bg-sky-700 hover:bg-sky-600 disabled:opacity-50 font-medium rounded text-sm transition-colors"
        >
          {submitting ? 'Generating…' : 'Generate history'}
        </button>
      </form>
    </div>
  )
}
