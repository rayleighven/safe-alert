import { describe, expect, it } from 'vitest'
import { findUrgentAnnouncement } from './announcementUrgency'

describe('findUrgentAnnouncement', () => {
  const future = '2099-01-01T00:00:00Z'
  const urgentRead = {
    announcement_id: 'a-1',
    title: 'Already read emergency',
    is_read: true,
    created_at: '2026-12-23T01:00:00Z',
    expires_at: future,
    categories: [{ category: 'Emergency' }],
  }
  const urgentUnread = {
    announcement_id: 'a-2',
    title: 'Unread emergency',
    is_read: false,
    created_at: '2026-12-22T01:00:00Z',
    expires_at: future,
    categories: [{ category: 'Alert' }],
  }

  it('skips read urgent announcements when unreadOnly is enabled', () => {
    expect(findUrgentAnnouncement([urgentRead, urgentUnread], new Date('2026-12-23T02:00:00Z'), { unreadOnly: true })?.announcement_id).toBe('a-2')
    expect(findUrgentAnnouncement([urgentRead], new Date('2026-12-23T02:00:00Z'), { unreadOnly: true })).toBeNull()
  })

  it('keeps returning the most recent urgent announcement by default', () => {
    expect(findUrgentAnnouncement([urgentRead, urgentUnread], new Date('2026-12-23T02:00:00Z'))?.announcement_id).toBe('a-1')
  })
})
