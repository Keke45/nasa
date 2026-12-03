import { useCallback, useEffect, useMemo, useState } from 'react'
import AlertsView from '../../components/AlertsView'
import AstronautDetail from '../../components/AstronautDetail'
import MissionOverview from '../../components/MissionOverview'
import {
  getAstronautDirectory,
  getMissionOverview,
} from '../../services/api'

export default function MissionControl() {
  const [overview, setOverview] = useState(null)
  const [alerts, setAlerts] = useState([])
  const [directoryList, setDirectoryList] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [view, setView] = useState('overview')
  const [selectedId, setSelectedId] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  const load = useCallback(async (silent = false) => {
    if (!silent) {
      setLoading(true)
    }
    setError('')

    const [overviewResult, directoryResult, alertsResult] =
      await Promise.allSettled([
        getMissionOverview(),
        getAstronautDirectory(),
        getAlerts({ status: 'ALL', limit: 500 }),
      ])

    if (overviewResult.status === 'fulfilled') {
      setOverview(overviewResult.value)
    } else {
      setError(
        overviewResult.reason?.message ||
          'Unable to load the mission overview.',
      )
    }

    if (directoryResult.status === 'fulfilled') {
      setDirectoryList(directoryResult.value)
    }

    if (alertsResult.status === 'fulfilled') {
      setAlerts(alertsResult.value.alerts ?? [])
    } else {
      setAlerts([])
    }

    if (!silent) {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true

    Promise.resolve().then(() => {
      if (active) {
        load()
      }
    })

    return () => {
      active = false
    }
  }, [load])

  useEffect(() => {
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') {
        load(true)
      }
    }, 30000)

    return () => window.clearInterval(timer)
  }, [load])

  const directory = useMemo(() => {
    const map = {}

    for (const entry of directoryList) {
      const id = entry.astronaut_id ?? entry.id
      if (id) {
        map[id] = entry
      }
    }

    return map
  }, [directoryList])

  const overviewEntry = useMemo(
    () =>
      (overview?.astronauts ?? []).find(
        (entry) => entry.astronaut_id === selectedId,
      ) ?? null,
    [overview, selectedId],
  )

  function selectAstronaut(astronautId) {
    setSelectedId(astronautId)
    setView('detail')
  }

  function refresh() {
    setRefreshKey((current) => current + 1)
    load()
  }

  if (view === 'detail' && selectedId) {
    return (
      <AstronautDetail
        astronautId={selectedId}
        directoryEntry={directory[selectedId]}
        overviewEntry={overviewEntry}
        refreshKey={refreshKey}
        onBack={() => setView('overview')}
        onViewAlerts={() => setView('alerts')}
      />
    )
  }

  if (view === 'alerts') {
    return (
      <>
        <div className="mission-control-bar">
          <button
            className="back-button"
            type="button"
            onClick={() => setView('overview')}
          >
            ← Mission overview
          </button>
        </div>
        <AlertsView
          overview={overview}
          directory={directory}
          alerts={alerts.length > 0 ? alerts : null}
          onAlertAction={load}
          onSelectAstronaut={selectAstronaut}
        />
      </>
    )
  }

  return (
    <MissionOverview
      overview={overview}
      directory={directory}
      loading={loading}
      error={error}
      onSelectAstronaut={selectAstronaut}
      onViewAlerts={() => setView('alerts')}
      onRefresh={refresh}
    />
  )
}
