import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Link } from 'react-router';
import { ArrowRight, Check, Plane } from 'lucide-react';
import { Traveller, type TravellerName } from '@/components/travellers';
import { listSubscriptions, saveSubscription, SignInRequiredError, type PlanName } from '@/lib/subscriptions';

const MAX_TARGET = 1_000_000;
// Lowest fares for January 2027, checked on 2026-12-23. Only a hint for choosing a target.
const plans: { name: PlanName; city: string; english: string; code: string; recentFare: number; traveller: TravellerName; ink: string }[] = [
  { name: 'tokyo', city: '東京', english: 'Taipei to Tokyo', code: 'TYO', recentFare: 9092, traveller: 'raincoat', ink: 'text-primary' },
  { name: 'seoul', city: '首爾', english: 'Taipei to Seoul', code: 'SEL', recentFare: 6573, traveller: 'skirt', ink: 'text-cobalt' },
  { name: 'london', city: '倫敦', english: 'Taipei to London', code: 'LON', recentFare: 22110, traveller: 'suit', ink: 'text-leaf' },
];
const twd = (amount: number) => `NT$${amount.toLocaleString('en-US')}`;

function PlanCard({ plan, target, onSaved }: { plan: (typeof plans)[number]; target: number | undefined; onSaved: (plan: PlanName, target: number) => void }) {
  const [value, setValue] = useState(target ? String(target) : '');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<'saved' | 'failed' | 'sign-in' | null>(null);
  const subscribed = target !== undefined;
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setMessage(null);
    try {
      const saved = await saveSubscription({ plan_name: plan.name, target_price: Number(value) });
      onSaved(plan.name, saved.target_price);
      setMessage('saved');
    } catch (error) { setMessage(error instanceof SignInRequiredError ? 'sign-in' : 'failed'); }
    finally { setBusy(false); }
  }
  const inputId = `target-${plan.name}`;
  return <article aria-labelledby={`plan-${plan.name}`} className="rounded-2xl bg-card p-6 sm:p-8">
    <div className="flex items-end justify-between border-b border-border">
      <Traveller name={plan.traveller} className="w-[120px]"/>
      <div className="flex flex-col items-end gap-3 pb-4">
        {subscribed && <span className="flex items-center gap-1.5 rounded-full border border-success px-3 py-1 text-xs font-medium text-success"><Check size={13}/>已訂閱</span>}
        <span className="flex items-center gap-2 text-xs text-muted-foreground">TPE<Plane size={14} className={plan.ink}/>{plan.code}</span>
      </div>
    </div>
    <h2 id={`plan-${plan.name}`} className="mt-5 text-[25px] font-bold">台北 ✈ {plan.city}</h2>
    <p className={`mt-1 text-xs font-medium ${plan.ink}`}>{plan.english}</p>
    <p className="mt-4 text-sm leading-7 text-muted-foreground">{subscribed ? <>目前目標價 <strong className="text-foreground">{twd(target)}</strong>，達標就寄信給你。</> : <>參考價：12/23 查到的 1 月最低票價約 {twd(plan.recentFare)}。</>}</p>
    <form onSubmit={submit} className="mt-5">
      <label htmlFor={inputId} className="mb-2 block text-[13px]">Target price / 目標價（新台幣）</label>
      <div className="flex flex-col gap-3 sm:flex-row md:flex-col">
        <input id={inputId} type="number" inputMode="numeric" required min={1} max={MAX_TARGET} step={1} value={value} onChange={event => { setValue(event.target.value); setMessage(null); }} placeholder={`例如 ${plan.recentFare}`} className="auth-input min-w-0 flex-1"/>
        <button type="submit" disabled={busy} className="primary-button">{busy ? '儲存中…' : subscribed ? '更新目標價' : '開始追蹤'}{!busy && <ArrowRight size={15}/>}</button>
      </div>
      {message === 'saved' && <p role="status" className="mt-3 text-xs leading-6 text-success">已儲存，票價達標時會寄信通知你。</p>}
      {message === 'failed' && <p role="alert" className="mt-3 text-xs leading-6 text-destructive">儲存失敗，請稍後再試。</p>}
      {message === 'sign-in' && <SignInAgain className="mt-3"/>}
    </form>
  </article>;
}

function SignInAgain({ className = '' }: { className?: string }) {
  return <p role="alert" className={`text-xs leading-6 text-destructive ${className}`}>登入已失效，請先登出，再<Link to="/sign-in" className="underline">重新登入</Link>。</p>;
}

/** The routes a signed-in user can track, each with its saved target price. */
export function RoutePlans() {
  const [targets, setTargets] = useState<Partial<Record<PlanName, number>> | null>(null);
  const [error, setError] = useState<'failed' | 'sign-in' | null>(null);
  const load = useCallback(() => {
    setError(null);
    listSubscriptions()
      .then(items => setTargets(Object.fromEntries(items.map(item => [item.plan_name, item.target_price]))))
      .catch(reason => setError(reason instanceof SignInRequiredError ? 'sign-in' : 'failed'));
  }, []);
  useEffect(load, [load]);
  if (error === 'sign-in') return <SignInAgain className="mt-10"/>;
  if (error) return <p role="alert" className="mt-10 text-sm text-destructive">無法載入你的訂閱。<button onClick={load} className="ml-2 underline">再試一次</button></p>;
  if (!targets) return <p role="status" className="mt-10 text-sm text-muted-foreground">Loading your routes / 正在載入你的航線…</p>;
  return <div className="mt-10 grid gap-8 md:grid-cols-2 lg:grid-cols-3">{plans.map(plan => <PlanCard key={plan.name} plan={plan} target={targets[plan.name]} onSaved={(name, target) => setTargets(current => ({ ...current, [name]: target }))}/>)}</div>;
}
