export function dashboardAccess(loading: boolean, user: { email?: string } | null): 'loading' | 'sign-in' | 'allowed' {
  if (loading) return 'loading';
  return user ? 'allowed' : 'sign-in';
}
