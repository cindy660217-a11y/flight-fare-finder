import { supabase } from '@/integrations/supabase/client';

export type PlanName = 'tokyo' | 'seoul' | 'london';
export type SubscriptionStatus = 'pending_payment' | 'active' | 'cancelled' | 'expired';
export type Subscription = {
  plan_name: PlanName;
  route: string;
  target_price: number;
  subscription_status: SubscriptionStatus;
  /** When the paid period ends, in UTC. Missing until the first payment. */
  current_period_end: string | null;
};
export type Account = { subscriptions: Subscription[]; monthly_price: number; test_mode: boolean };

/** The login was missing, expired, or rejected by the API. */
export class SignInRequiredError extends Error {}

/** Calls the subscription API as the signed-in user. The API reads the email from the token, so it is never sent. */
async function request(path: string, body?: object): Promise<Response> {
  const { data } = await supabase.auth.getSession();
  if (!data.session) throw new SignInRequiredError();
  const response = await fetch(`${import.meta.env['VITE_API_URL']}${path}`, {
    ...(body && { method: 'POST', body: JSON.stringify(body) }),
    headers: {
      Authorization: `Bearer ${data.session.access_token}`,
      ...(body && { 'Content-Type': 'application/json' }),
    },
  });
  if (response.status === 401 || response.status === 403) throw new SignInRequiredError();
  if (!response.ok) throw new Error(`Subscription API responded with ${response.status}`);
  return response;
}

export async function loadAccount() {
  return (await request('/subscriptions')).json() as Promise<Account>;
}

/**
 * Saves the target price. A paid subscription is updated in place. Otherwise the API answers with a
 * form that takes the browser to ECPay's payment page, and this returns 'checkout'.
 */
export async function saveSubscription(subscription: { plan_name: PlanName; target_price: number }): Promise<'saved' | 'checkout'> {
  const response = await request('/subscribe', subscription);
  if (!response.headers.get('content-type')?.startsWith('text/html')) return 'saved';
  const page = await response.text();
  document.open();
  document.write(page);
  document.close();
  return 'checkout';
}

export async function cancelSubscription(route: string) {
  await request('/cancel', { route });
}
