import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate } from '@tanstack/react-router';
import { ArrowRight, Eye, EyeOff, LockKeyhole, ArrowLeft } from 'lucide-react';
import { Brand, Footer } from '@/components/brand';
import { useAuth } from '@/hooks/use-auth';
import { supabase } from '@/integrations/supabase/client';

export function AuthPage({ mode }: { mode: 'sign-in' | 'sign-up' }) {
  const signup = mode === 'sign-up';
  const { user, loading } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [confirmation, setConfirmation] = useState(false);
  const [hydrated, setHydrated] = useState(false);
  useEffect(() => { setHydrated(true); }, []);
  useEffect(() => { if (!loading && user) void navigate({ to: '/app', replace: true }); }, [loading, user, navigate]);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError('');
    try {
      if (signup) {
        const { data, error: authError } = await supabase.auth.signUp({ email: email.trim(), password, options: { emailRedirectTo: window.location.origin } });
        if (authError) { setError(authError.message); return; }
        if (!data.session) { setConfirmation(true); return; }
      } else {
        const { error: authError } = await supabase.auth.signInWithPassword({ email: email.trim(), password });
        if (authError) { setError(authError.message); return; }
      }
      await navigate({ to: '/app' });
    } catch { setError('Unable to connect. Please try again. / 連線失敗，請稍後再試。'); }
    finally { setBusy(false); }
  }
  return <div className="flex min-h-screen flex-col"><header className="site-width flex h-[94px] items-center justify-between border-b border-border"><Brand/><Link to="/" className="flex items-center gap-2 text-xs text-muted-foreground"><ArrowLeft size={14}/><span className="hidden sm:inline">Back to home / 返回首頁</span></Link></header>
    <main className="site-width flex flex-1 items-center justify-center py-16"><section className="reveal w-full max-w-[420px] rounded-2xl border border-border bg-card p-7 sm:p-9"><span className="mb-6 flex h-12 w-12 items-center justify-center rounded-xl bg-primary/15 text-primary"><LockKeyhole size={23}/></span><p className="text-[10px] tracking-[.15em] text-primary">YOUR NEXT ADVENTURE STARTS HERE</p><h1 className="mt-3 text-2xl font-semibold">{signup ? 'Create an account / 註冊' : 'Welcome back / 歡迎回來'}</h1><p className="mt-3 text-xs leading-6 text-muted-foreground">{signup ? '建立帳號，讓下一趟旅行在預算內起飛。' : '登入你的帳號，準備迎接下一趟旅程。'}</p>
      {confirmation ? <div role="status" className="mt-7 rounded-lg border border-primary/30 bg-primary/10 p-4 text-sm leading-7">Check your email to confirm your account. / 請查看電子郵件以確認帳號。<Link to="/sign-in" className="mt-3 block text-primary">Sign in / 登入<ArrowRight size={14} className="ml-2 inline"/></Link></div> : <form onSubmit={submit} className="mt-7 space-y-5">
        <div><label htmlFor="email" className="mb-2 block text-xs">Email / 電子郵件</label><input id="email" name="email" type="email" autoComplete="email" required value={email} onChange={e => setEmail(e.target.value)} placeholder="you@example.com" className="auth-input"/></div>
        <div><label htmlFor="password" className="mb-2 block text-xs">Password / 密碼</label><div className="relative"><input id="password" name="password" type={visible ? 'text' : 'password'} autoComplete={signup ? 'new-password' : 'current-password'} required minLength={signup ? 6 : 1} value={password} onChange={e => setPassword(e.target.value)} placeholder={signup ? 'At least 6 characters / 至少 6 個字元' : 'Enter your password / 輸入密碼'} className="auth-input !pr-12"/><button type="button" aria-label={visible ? 'Hide password' : 'Show password'} onClick={() => setVisible(v => !v)} className="absolute right-3 top-3.5 text-muted-foreground">{visible ? <EyeOff size={18}/> : <Eye size={18}/>}</button></div></div>
        {error && <p role="alert" className="text-xs leading-6 text-destructive">{error}</p>}
        <button type="submit" disabled={!hydrated || busy} className="primary-button w-full">{busy ? 'Please wait / 請稍候…' : signup ? 'Create account / 建立帳號' : 'Sign in / 登入'}{!busy && <ArrowRight size={15}/>}</button>
      </form>}
      <div className="mt-6 border-t border-border pt-5 text-center text-xs text-muted-foreground">{signup ? 'Already have an account? / 已經有帳號？' : 'New here? / 還沒有帳號？'}<Link to={signup ? '/sign-in' : '/sign-up'} className="mt-2 block font-medium text-primary">{signup ? 'Sign in / 登入' : 'Create an account / 註冊'}</Link></div>
    </section></main><Footer/></div>;
}
