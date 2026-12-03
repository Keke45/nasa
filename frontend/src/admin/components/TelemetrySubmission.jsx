import { useEffect, useState } from 'react'
import HealthSubmissionForm from '../../components/HealthSubmissionForm'
import SimulatorPanel from '../../components/SimulatorPanel'
import { getAstronautDirectory } from '../../services/api'

export default function TelemetrySubmission() {
  const [astronauts, setAstronauts] = useState([])
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true

    getAstronautDirectory()
      .then((directory) => {
        if (!active) {
          return
        }

        setAstronauts(
          directory.map((entry) => ({
            id: entry.astronaut_id ?? entry.id,
            name:
              entry.full_name ??
              entry.name ??
              entry.astronaut_id ??
              entry.id,
            role: entry.mission_role ?? entry.role ?? '',
          })),
        )
      })
      .catch((err) => {
        if (active) {
          setError(err.message || 'Unable to load astronauts')
        }
      })

    return () => {
      active = false
    }
  }, [])

  return (
    <div>
      <div className="section-heading">
        <div>
          <h2>Submit telemetry</h2>
          <p className="section-note">
            Record a manual reading or generate simulated history for
            testing.
          </p>
        </div>
      </div>

      {error && (
        <p className="alert alert-error" role="alert">
          {error}
        </p>
      )}

      <div className="telemetry-admin-grid">
        <HealthSubmissionForm astronautList={astronauts} />
        <SimulatorPanel astronautList={astronauts} />
      </div>
    </div>
  )
}
