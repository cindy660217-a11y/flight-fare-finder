import { supabase } from '@/integrations/supabase/client';

export type PlanName = 'tokyo' | 'seoul' | 'london';
export type Subscription = { plan_name: PlanName; target_price: number };

/** The login was missing, expired, or rejected by the API. */
export class SignInRequiredError extends Error {}

/** Calls the subscription API as the signed-in user. The API reads the email from the token, so it is never sent. */
async function request<T>(path: string, init?: { method: 'POST'; body: string }): Promise<T> {
  const { data } = await supabase.auth.getSession();
  if (!data.session) throw new SignInRequiredError();
  const response = await fetch(`${import.meta.env['VITE_API_URL']}${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${data.session.access_token}`,
      ...(init && { 'Content-Type': 'application/json' }),
    },
  });
  if (response.status === 401 || response.status === 403) throw new SignInRequiredError();
  if (!response.ok) throw new Error(`Subscription API responded with ${response.status}`);
  return response.json() as Promise<T>;
}

export async function listSubscriptions() {
  return (await request<{ subscriptions: Subscription[] }>('/subscriptions')).subscriptions;
}

export function saveSubscription(subscription: Subscription) {
  return request<Subscription>('/subscribe', { method: 'POST', body: JSON.stringify(subscription) });
}
