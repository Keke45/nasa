import { useEffect, useState } from 'react'
import { buildNotifications } from '../../lib/portal'
import {
  getNotifications,
  markNotificationRead,
} from '../../services/api'
import PortalIcon from './PortalIcon'
import {
  EmptyState,
  InfoNote,
  NotificationItem,
  Panel,
  SectionHeading,
} from './shared'

const FILTERS = [
  'All',
  'Health alert',
  'Sleep',
  'Assessment',
  'Monitoring',
]

export default function NotificationsView({ astronautId, analysis }) {
  const [filter, setFilter] = useState('All')
  const [stored, setStored] = useState([])
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    if (!astronautId) return undefined

    getNotifications(astronautId)
      .then((body) => {
        if (!active) return
        setStored(body.notifications ?? [])
        setError('')
      })
      .catch((err) => {
        if (!active) return
        setStored([])
        setError(err.message || 'Unable to load stored notifications')
      })

    return () => {
      active = false
    }
  }, [astronautId, analysis?.reading?.id])

  async function handleRead(notificationId) {
    try {
      await markNotificationRead(notificationId)
      setStored((current) =>
        current.map((item) =>
          item.id === notificationId
            ? { ...item, is_read: true, read_at: new Date().toISOString() }
            : item,
        ),
      )
    } catch (err) {
      setError(err.message || 'Unable to mark notification as read')
    }
  }

  const storedNotifications = stored.map((item) => ({
    id: `stored-${item.id}`,
    remote_id: item.id,
    category: item.category || 'Health alert',
    title: item.title,
    body: item.body,
    timestamp: item.created_at,
    tone: item.severity || 'NORMAL',
    unread: !item.is_read,
  }))
  const notifications = storedNotifications.length
    ? storedNotifications
    : buildNotifications(analysis)
  const unread = notifications.filter(
    (notification) => notification.unread,
  ).length
  const visible =
    filter === 'All'
      ? notifications
      : notifications.filter(
          (notification) => notification.category === filter,
        )

  return (
    <>
      <Panel>
        <SectionHeading
          eyebrow="Notifications"
          title="Your monitoring updates"
          description={
            unread > 0
              ? `${unread} unread update${
                  unread === 1 ? '' : 's'
                } from your latest assessment.`
              : 'No unread updates from your latest assessment.'
          }
        />

        {error && (
          <p className="alert alert-error" role="alert">
            {error}
          </p>
        )}

        <div className="portal-toolbar notification-toolbar">
          <div className="filter-tabs" role="tablist">
            {FILTERS.map((option) => {
              const count =
                option === 'All'
                  ? notifications.length
                  : notifications.filter(
                      (notification) =>
                        notification.category === option,
                    ).length

              return (
                <button
                  key={option}
                  className={`filter-tab ${
                    filter === option ? 'is-active' : ''
                  }`}
                  type="button"
                  role="tab"
                  aria-selected={filter === option}
                  onClick={() => setFilter(option)}
                >
                  {option}
                  <span>{count}</span>
                </button>
              )
            })}
          </div>
        </div>

        {visible.length > 0 ? (
          <ul className="notification-list">
            {visible.map((notification) => (
              <NotificationItem
                key={notification.id}
                notification={notification}
                onRead={handleRead}
              />
            ))}
          </ul>
        ) : (
          <EmptyState
            icon="notifications"
            title="Nothing in this category"
            message="There are no notifications matching this filter."
          />
        )}
      </Panel>

      <Panel>
        <SectionHeading
          eyebrow="Messages"
          title="Mission medical messages"
          description="Direct messages from authorised mission medical personnel appear here."
        />

        <div className="message-center">
          <span className="message-center-icon">
            <PortalIcon name="message" />
          </span>
          <div>
            <strong>No new messages</strong>
            <p>
              There are no messages from mission medical personnel at
              this time. If you need to discuss a health concern,
              contact the medical team directly.
            </p>
          </div>
        </div>

        <InfoNote>
          Notifications are generated from monitoring activity and are
          stored for review. They are decision support, not a diagnosis.
        </InfoNote>
      </Panel>
    </>
  )
}
