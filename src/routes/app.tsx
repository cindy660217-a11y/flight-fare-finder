import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { ArrowRight, Plane, LogOut, Radar } from 'lucide-react';
import { Brand, Footer } from '@/components/brand';
import { Traveller } from '@/components/travellers';
import { useAuth } from '@/hooks/use-auth';
import { supabase } from '@/integrations/supabase/client';
import { dashboardAccess } from '@/lib/auth-access';
import { usePageMeta } from '@/hooks/use-page-meta';
const meta = {
  title: 'Your dashboard / 儀表板 — Flight Price Notifier',
  description: 'Your personal Flight Price Notifier dashboard. Route tracking is coming soon.',
  ogTitle: 'Your dashboard — Flight Price Notifier',
  ogDescription: '你的航線追蹤儀表板即將上線。',
  noindex: true,
};
export function Dashboard() {
  usePageMeta(meta);
  const { user, loading } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const signingOut = useRef(false);
  const access = dashboardAccess(loading, user);
  useEffect(() => { if (access === 'sign-in' && !signingOut.current) void navigate('/sign-in', { replace: true }); }, [access, navigate]);
  async function signOut() {
    signingOut.current = true;
    setBusy(true); setError('');
    try { const { error: authError } = await supabase.auth.signOut(); if (authError) { signingOut.current = false; setError(authError.message); return; } await navigate('/', { replace: true }); }
    catch { signingOut.current = false; setError('Unable to sign out. Please try again.'); }
    finally { setBusy(false); }
  }
  if (access !== 'allowed' || !user) return <div className="flex min-h-screen items-center justify-center text-sm text-muted-foreground" role="status">Loading your account / 正在載入帳號…</div>;
  return <div className="flex min-h-screen flex-col"><header className="site-width flex h-[94px] items-center justify-between gap-4 border-b border-border"><Brand/><button onClick={signOut} disabled={busy} className="flex shrink-0 items-center gap-2 rounded-full border border-foreground/40 px-4 py-2.5 text-xs text-muted-foreground hover:text-foreground"><LogOut size={14}/>{busy ? 'Signing out…' : 'Sign Out / 登出'}</button></header><main className="site-width flex-1 py-14"><p className="text-[11px] tracking-[.12em] text-primary">YOUR TRAVEL SPACE</p><h1 className="mt-4 break-words text-2xl font-bold sm:text-3xl">Hi {user.email}</h1><p className="mt-3 text-sm text-muted-foreground">歡迎回來，下一趟冒險正在等你。</p>{error && <p role="alert" className="mt-4 text-destructive">{error}</p>}<section className="relative mt-10 flex flex-col items-center overflow-hidden rounded-2xl bg-card px-6 py-16 text-center"><Traveller name="parent" soft className="absolute bottom-4 left-4 hidden w-[230px] lg:block"/><Traveller name="lookup" className="absolute bottom-4 right-4 hidden w-[230px] lg:block"/><span className="mb-7 flex h-20 w-20 items-center justify-center rounded-full border-2 border-primary text-primary"><Radar size={36} strokeWidth={1.4}/></span><span className="text-[11px] tracking-wider text-primary">COMING SOON / 即將上線</span><h2 className="mt-4 text-2xl font-bold">你的航線追蹤儀表板即將上線</h2><p className="mt-4 max-w-lg text-sm leading-7 text-muted-foreground">你的航線追蹤儀表板即將上線 — 下一個里程碑會加上訂閱航線的功能。</p><p className="mt-3 max-w-md text-xs leading-6 text-muted-foreground">Your dashboard is coming soon. Route-subscription will be added in the next milestone.</p><div className="mt-8 flex items-center gap-4 text-xs text-muted-foreground"><span>台北 TPE</span><Plane size={16} className="text-primary"/><span>東京 · 首爾</span></div><Link to="/" className="mt-10 flex items-center gap-2 text-xs text-primary">Explore Flight Price Notifier<ArrowRight size={14}/></Link></section></main><Footer/></div>;
}
