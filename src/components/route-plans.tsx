import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router';
import { ArrowRight, Check, Plane } from 'lucide-react';
import { Traveller, type TravellerName } from '@/components/travellers';
import { cancelSubscription, loadAccount, saveSubscription, SignInRequiredError, type Account, type PlanName, type Subscription, type SubscriptionStatus } from '@/lib/subscriptions';

const MAX_TARGET = 1_000_000;
// Lowest fares for January 2027, checked on 2026-12-23. Only a hint for choosing a target.
const plans: { name: PlanName; city: string; english: string; code: string; recentFare: number; traveller: TravellerName; ink: string }[] = [
  { name: 'tokyo', city: '東京', english: 'Taipei to Tokyo', code: 'TYO', recentFare: 9092, traveller: 'raincoat', ink: 'text-primary' },
  { name: 'seoul', city: '首爾', english: 'Taipei to Seoul', code: 'SEL', recentFare: 6573, traveller: 'skirt', ink: 'text-cobalt' },
  { name: 'london', city: '倫敦', english: 'Taipei to London', code: 'LON', recentFare: 22110, traveller: 'suit', ink: 'text-leaf' },
];
const twd = (amount: number) => `NT$${amount.toLocaleString('en-US')}`;

const taipeiDate = (utc: string) => new Date(utc).toLocaleDateString('zh-TW', { timeZone: 'Asia/Taipei' });
type Plan = (typeof plans)[number];
type Message = 'saved' | 'failed' | 'cancel-failed' | 'sign-in';

const badges: Record<SubscriptionStatus, { label: string; className: string }> = {
  active: { label: '已訂閱', className: 'border-success text-success' },
  pending_payment: { label: '未完成付款', className: 'border-destructive text-destructive' },
  cancelled: { label: '已取消', className: 'border-foreground/40 text-muted-foreground' },
  expired: { label: '已結束', className: 'border-foreground/40 text-muted-foreground' },
};

function PlanSummary({ plan, subscription }: { plan: Plan; subscription: Subscription | undefined }) {
  if (!subscription) return <>參考價：12/23 查到的 1 月最低票價約 {twd(plan.recentFare)}。</>;
  const target = <strong className="text-foreground">{twd(subscription.target_price)}</strong>;
  const end = subscription.current_period_end && taipeiDate(subscription.current_period_end);
  switch (subscription.subscription_status) {
    case 'active': return <>目前目標價 {target}，達標就寄信給你。{end && <>下次扣款日約 {end}。</>}</>;
    case 'cancelled': return <>有效至 {end}，在那之前票價低於 {target} 仍會通知你，之後不再扣款。</>;
    case 'expired': return <>訂閱已結束，目前不會收到通知。重新訂閱就能繼續追蹤。</>;
    case 'pending_payment': return <>目標價 {target} 已儲存，完成付款後才會開始通知。</>;
  }
}

function PlanCard({ plan, subscription, price, onChanged }: { plan: Plan; subscription: Subscription | undefined; price: number; onChanged: () => Promise<void> }) {
  const [value, setValue] = useState(subscription ? String(subscription.target_price) : '');
  const [busy, setBusy] = useState<'save' | 'cancel' | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [message, setMessage] = useState<Message | null>(null);
  const status = subscription?.subscription_status;
  const paid = status === 'active' || status === 'cancelled';
  const action = paid ? '更新目標價' : status === 'pending_payment' ? '完成付款' : status === 'expired' ? '重新訂閱' : '訂閱並付款';
  async function run(kind: 'save' | 'cancel', failure: Message, work: () => Promise<Message | null>) {
    setBusy(kind); setMessage(null);
    try { setMessage(await work()); }
    catch (error) { setMessage(error instanceof SignInRequiredError ? 'sign-in' : failure); }
    finally { setBusy(null); }
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void run('save', 'failed', async () => {
      if (await saveSubscription({ plan_name: plan.name, target_price: Number(value) }) === 'checkout') return null;
      await onChanged();
      return 'saved';
    });
  }
  function cancel() {
    if (!subscription) return;
    void run('cancel', 'cancel-failed', async () => {
      await cancelSubscription(subscription.route);
      setConfirming(false);
      await onChanged();
      return null;
    });
  }
  const inputId = `target-${plan.name}`;
  return <article aria-labelledby={`plan-${plan.name}`} className="rounded-2xl bg-card p-6 sm:p-8">
    <div className="flex items-end justify-between border-b border-border">
      <Traveller name={plan.traveller} className="w-[120px]"/>
      <div className="flex flex-col items-end gap-3 pb-4">
        {status && <span className={`flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${badges[status].className}`}>{status === 'active' && <Check size={13}/>}{badges[status].label}</span>}
        <span className="flex items-center gap-2 text-xs text-muted-foreground">TPE<Plane size={14} className={plan.ink}/>{plan.code}</span>
      </div>
    </div>
    <h2 id={`plan-${plan.name}`} className="mt-5 text-[25px] font-bold">台北 ✈ {plan.city}</h2>
    <p className={`mt-1 text-xs font-medium ${plan.ink}`}>{plan.english}</p>
    <p className="mt-4 text-sm leading-7 text-muted-foreground"><PlanSummary plan={plan} subscription={subscription}/></p>
    <form onSubmit={submit} className="mt-5">
      <label htmlFor={inputId} className="mb-2 block text-[13px]">Target price / 目標價（新台幣）</label>
      <div className="flex flex-col gap-3 sm:flex-row md:flex-col">
        <input id={inputId} type="number" inputMode="numeric" required min={1} max={MAX_TARGET} step={1} value={value} onChange={event => { setValue(event.target.value); setMessage(null); }} placeholder={`例如 ${plan.recentFare}`} className="auth-input min-w-0 flex-1"/>
        <button type="submit" disabled={busy !== null} className="primary-button">{busy === 'save' ? '處理中…' : action}{busy !== 'save' && <ArrowRight size={15}/>}</button>
      </div>
      {!paid && <p className="mt-3 text-xs leading-6 text-muted-foreground">這條航線每月 {twd(price)}，由綠界信用卡自動扣款，可隨時取消。</p>}
    </form>
    {status === 'active' && (confirming
      ? <div className="mt-4 text-xs leading-6"><p>取消後不再扣款，已付費的期間內仍會通知你。</p><div className="mt-2 flex gap-5"><button type="button" onClick={cancel} disabled={busy !== null} className="font-medium text-destructive underline">{busy === 'cancel' ? '取消中…' : '確定取消'}</button><button type="button" onClick={() => setConfirming(false)} disabled={busy !== null} className="underline">保留訂閱</button></div></div>
      : <button type="button" onClick={() => { setConfirming(true); setMessage(null); }} className="mt-4 text-xs text-muted-foreground underline hover:text-foreground">取消訂閱</button>)}
    {message === 'saved' && <p role="status" className="mt-3 text-xs leading-6 text-success">已儲存新的目標價。</p>}
    {message === 'failed' && <p role="alert" className="mt-3 text-xs leading-6 text-destructive">儲存失敗，請稍後再試。</p>}
    {message === 'cancel-failed' && <p role="alert" className="mt-3 text-xs leading-6 text-destructive">取消沒有成功，訂閱仍然有效。請稍後再試。</p>}
    {message === 'sign-in' && <SignInAgain className="mt-3"/>}
  </article>;
}

function SignInAgain({ className = '' }: { className?: string }) {
  return <p role="alert" className={`text-xs leading-6 text-destructive ${className}`}>登入已失效，請先登出，再<Link to="/sign-in" className="underline">重新登入</Link>。</p>;
}

const CONFIRM_ATTEMPTS = 10;

/** What happened at ECPay, from the address it returns to. Display only: the API decides what is paid. */
function PurchaseNotice({ outcome, confirmed, waiting }: { outcome: string | null; confirmed: boolean; waiting: boolean }) {
  if (outcome === 'failed') return <p role="alert" className="mt-8 text-sm leading-7 text-destructive">付款沒有完成，請再試一次，或換一張信用卡。</p>;
  if (outcome !== 'success') return null;
  if (confirmed) return <p role="status" className="mt-8 text-sm leading-7 text-success">付款成功，訂閱已生效。</p>;
  return <p role="status" className="mt-8 text-sm leading-7 text-muted-foreground">{waiting ? '已收到付款，正在等綠界確認…' : '綠界還沒有確認這筆付款。請過幾分鐘重新整理，先不要重複付款。'}</p>;
}

/** The routes a signed-in user can track, each with its target price and payment status. */
export function RoutePlans() {
  const [params] = useSearchParams();
  const outcome = params.get('purchase');
  const [account, setAccount] = useState<Account | null>(null);
  const [error, setError] = useState<'failed' | 'sign-in' | null>(null);
  const [attempts, setAttempts] = useState(0);
  const load = useCallback(async () => {
    setError(null);
    try { setAccount(await loadAccount()); }
    catch (reason) { setError(reason instanceof SignInRequiredError ? 'sign-in' : 'failed'); }
  }, []);
  useEffect(() => { void load(); }, [load]);
  // ECPay confirms the payment to the API separately, which can take a little longer than the browser's return.
  const confirmed = account?.subscriptions.some(item => item.route === params.get('route') && item.subscription_status === 'active') ?? false;
  const waiting = outcome === 'success' && account !== null && !confirmed && attempts < CONFIRM_ATTEMPTS;
  useEffect(() => {
    if (!waiting) return;
    const timer = setTimeout(() => { void load().then(() => setAttempts(count => count + 1)); }, 3000);
    return () => clearTimeout(timer);
  }, [waiting, attempts, load]);
  if (error === 'sign-in') return <SignInAgain className="mt-10"/>;
  if (error) return <p role="alert" className="mt-10 text-sm text-destructive">無法載入你的訂閱。<button onClick={() => void load()} className="ml-2 underline">再試一次</button></p>;
  if (!account) return <p role="status" className="mt-10 text-sm text-muted-foreground">Loading your routes / 正在載入你的航線…</p>;
  return <>
    <PurchaseNotice outcome={outcome} confirmed={confirmed} waiting={waiting}/>
    {account.test_mode && <p className="mt-8 rounded-xl border border-border px-4 py-3 text-xs leading-6 text-muted-foreground">付款目前是綠界測試環境，不會真的扣款。請使用測試卡 4311-9522-2222-2222，不要輸入真實卡號。</p>}
    <div className="mt-10 grid gap-8 md:grid-cols-2 lg:grid-cols-3">{plans.map(plan => <PlanCard key={plan.name} plan={plan} price={account.monthly_price} subscription={account.subscriptions.find(item => item.plan_name === plan.name)} onChanged={load}/>)}</div>
  </>;
}
