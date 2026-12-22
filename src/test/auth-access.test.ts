import { describe, expect, it } from 'vitest';
import { dashboardAccess } from '@/lib/auth-access';
describe('Private dashboard', () => {
  it('keeps the dashboard hidden while the user is validated', () => { expect(dashboardAccess(true, { email: 'traveler@example.com' })).toBe('loading'); });
  it('sends visitors without an account session to sign-in', () => { expect(dashboardAccess(false, null)).toBe('sign-in'); });
  it('allows a validated signed-in user into the dashboard', () => { expect(dashboardAccess(false, { email: 'traveler@example.com' })).toBe('allowed'); });
});
