const API_BASE_URL = '/api'
const INTELLIGENCE_API_BASE_URL =
  import.meta.env.VITE_INTELLIGENCE_API_BASE_URL || '/intelligence-api'
const SESSION_KEY = 'astra.session'

export function getSession() {
  try {
    const raw = window.localStorage.getItem(SESSION_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

export function setSession(session) {
  window.localStorage.setItem(SESSION_KEY, JSON.stringify(session))
}

export function clearSession() {
  window.localStorage.removeItem(SESSION_KEY)
}

function authorizationHeader() {
  const session = getSession()
  return session?.token
    ? { Authorization: `Bearer ${session.token}` }
    : {}
}

async function apiFetch(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: {
      ...authorizationHeader(),
      ...(options.headers || {}),
    },
  })

  if (
    response.status === 401 &&
    !String(url).endsWith('/auth/login')
  ) {
    clearSession()
  }

  return response
}

async function readError(response) {
  try {
    const body = await response.json()

    if (typeof body === 'string') {
      return body
    }

    if (body.detail) {
      return body.detail
    }

    if (body.error) {
      return body.error
    }

    return JSON.stringify(body)
  } catch {
    return `Request failed with status ${response.status}`
  }
}

export async function login(username, password) {
  const response = await fetch(`${API_BASE_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })

  const body = await response.json().catch(() => ({}))

  if (!response.ok) {
    throw new Error(
      body.error || body.detail || 'Unable to sign in',
    )
  }

  return body
}

export async function checkServerHealth() {
  const response = await apiFetch(`${API_BASE_URL}/health`)

  if (!response.ok) {
    throw new Error('Unable to connect to the backend')
  }

  return response.json()
}

export async function getMissionOverview() {
  const response = await apiFetch(
    `${INTELLIGENCE_API_BASE_URL}/mission/overview`,
  )

  if (!response.ok) {
    throw new Error(await readError(response))
  }

  return response.json()
}

// Register a new astronaut.
export async function registerAstronaut(formData) {
  const response = await apiFetch(`${API_BASE_URL}/astronauts`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(formData),
  })

  const data = await response.json()

  if (!response.ok) {
    throw new Error(
      data.error || data.message || 'Registration failed',
    )
  }

  return data
}

// Retrieve all registered astronauts.
export async function getAstronauts() {
  const response = await apiFetch(`${API_BASE_URL}/astronauts`)

  if (!response.ok) {
    throw new Error('Unable to retrieve astronaut records')
  }

  return response.json()
}

// Retrieve all registered astronaut health profiles.
export async function getHealthProfiles() {
  const response = await apiFetch(`${API_BASE_URL}/health-profiles`)

  if (!response.ok) {
    throw new Error('Unable to retrieve health profiles')
  }

  return response.json()
}

export async function getMissionAlerts() {
  const response = await apiFetch(
    `${INTELLIGENCE_API_BASE_URL}/mission/alerts`,
  )

  if (!response.ok) {
    throw new Error(await readError(response))
  }

  return response.json()
}

export async function getAnalysis(astronautId, { readingId } = {}) {
  const query = readingId
    ? `?reading_id=${encodeURIComponent(readingId)}`
    : ''
  const response = await apiFetch(
    `${INTELLIGENCE_API_BASE_URL}/analysis/${encodeURIComponent(
      astronautId,
    )}${query}`,
  )

  if (!response.ok) {
    throw new Error(await readError(response))
  }

  return response.json()
}

export async function getReadings(astronautId, { limit = 5000 } = {}) {
  const response = await apiFetch(
    `${INTELLIGENCE_API_BASE_URL}/readings/${encodeURIComponent(
      astronautId,
    )}?limit=${limit}`,
  )

  if (!response.ok) {
    throw new Error(await readError(response))
  }

  return response.json()
}

export async function getAstronautDirectory() {
  const response = await apiFetch(`${API_BASE_URL}/astronauts`)

  if (!response.ok) {
    throw new Error(await readError(response))
  }

  const body = await response.json()
  return Array.isArray(body) ? body : body.astronauts ?? []
}

export async function submitTelemetry(payload) {
  const response = await apiFetch(`${API_BASE_URL}/telemetry`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })

  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(
      body.message || body.error || 'Telemetry submission failed',
    )
  }

  return response.json()
}

export async function getAlerts({
  astronautId,
  status = 'ACTIVE',
  severity,
  limit = 200,
} = {}) {
  const params = new URLSearchParams()
  if (astronautId) params.set('astronaut_id', astronautId)
  if (status) params.set('status', status)
  if (severity) params.set('severity', severity)
  params.set('limit', String(limit))

  const response = await apiFetch(
    `${INTELLIGENCE_API_BASE_URL}/alerts?${params.toString()}`,
  )

  if (!response.ok) {
    throw new Error(await readError(response))
  }

  return response.json()
}

async function alertAction(alertId, action, note = '') {
  const response = await apiFetch(
    `${INTELLIGENCE_API_BASE_URL}/alerts/${encodeURIComponent(
      alertId,
    )}/${action}`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ note }),
    },
  )

  if (!response.ok) {
    throw new Error(await readError(response))
  }

  return response.json()
}

export function acknowledgeAlert(alertId, note = '') {
  return alertAction(alertId, 'acknowledge', note)
}

export function resolveAlert(alertId, note = '') {
  return alertAction(alertId, 'resolve', note)
}

export function reopenAlert(alertId) {
  return alertAction(alertId, 'reopen')
}

export async function getNotifications(
  astronautId,
  { unread = false } = {},
) {
  const params = new URLSearchParams()
  if (unread) params.set('unread', '1')
  const suffix = params.toString() ? `?${params.toString()}` : ''

  const response = await apiFetch(
    `${INTELLIGENCE_API_BASE_URL}/notifications/${encodeURIComponent(
      astronautId,
    )}${suffix}`,
  )

  if (!response.ok) {
    throw new Error(await readError(response))
  }

  return response.json()
}

export async function markNotificationRead(notificationId) {
  const response = await apiFetch(
    `${INTELLIGENCE_API_BASE_URL}/notifications/${encodeURIComponent(
      notificationId,
    )}/read`,
    { method: 'POST' },
  )

  if (!response.ok) {
    throw new Error(await readError(response))
  }

  return response.json()
}

export async function getNotificationPreferences(astronautId) {
  const response = await apiFetch(
    `${INTELLIGENCE_API_BASE_URL}/preferences/${encodeURIComponent(
      astronautId,
    )}`,
  )

  if (!response.ok) {
    throw new Error(await readError(response))
  }

  return response.json()
}

export async function saveNotificationPreferences(
  astronautId,
  preferences,
) {
  const response = await apiFetch(
    `${INTELLIGENCE_API_BASE_URL}/preferences/${encodeURIComponent(
      astronautId,
    )}`,
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(preferences),
    },
  )

  if (!response.ok) {
    throw new Error(await readError(response))
  }

  return response.json()
}

export async function runSimulator(payload) {
  const response = await apiFetch(`${API_BASE_URL}/simulator`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })

  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(
      body.message || body.error || 'Simulation failed',
    )
  }

  return response.json()
}
