import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router';
import { LogOut } from 'lucide-react';
import { Brand, Footer } from '@/components/brand';
import { RoutePlans } from '@/components/route-plans';
import { useAuth } from '@/hooks/use-auth';
import { supabase } from '@/integrations/supabase/client';
import { dashboardAccess } from '@/lib/auth-access';
import { usePageMeta } from '@/hooks/use-page-meta';
const meta = {
  title: 'Your dashboard / 儀表板 — Flight Price Notifier',
  description: 'Choose a route and a target price, and get an email when the fare drops.',
  ogTitle: 'Your dashboard — Flight Price Notifier',
  ogDescription: '選擇航線與目標價，機票降價就通知你。',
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
  return <div className="flex min-h-screen flex-col"><header className="site-width flex h-[94px] items-center justify-between gap-4 border-b border-border"><Brand/><button onClick={signOut} disabled={busy} className="flex shrink-0 items-center gap-2 rounded-full border border-foreground/40 px-4 py-2.5 text-xs text-muted-foreground hover:text-foreground"><LogOut size={14}/>{busy ? 'Signing out…' : 'Sign Out / 登出'}</button></header><main className="site-width flex-1 py-14"><p className="text-[11px] tracking-[.12em] text-primary">YOUR TRAVEL SPACE</p><h1 className="mt-4 break-words text-2xl font-bold sm:text-3xl">Hi {user.email}</h1><p className="mt-3 text-sm text-muted-foreground">選一條航線，設定目標價並訂閱，票價達標就寄信通知你。</p>{error && <p role="alert" className="mt-4 text-destructive">{error}</p>}<RoutePlans/><p className="mt-8 text-xs leading-6 text-muted-foreground">每 30 分鐘檢查一次下個月的最低票價。同一條航線 24 小時內最多通知一次，除非票價又大幅下降。</p></main><Footer/></div>;
}
