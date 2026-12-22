import { Link } from '@tanstack/react-router';
import { Plane } from 'lucide-react';

export function Brand() {
  return <Link to="/" className="flex min-w-0 items-center gap-2.5" aria-label="Flight Price Notifier home">
    <span className="brand-icon shrink-0"><Plane size={21} strokeWidth={1.8} className="-rotate-12" /></span>
    <span className="text-[14px] font-semibold tracking-tight sm:text-[16px]">Flight Price Notifier<span className="mt-0.5 block text-[10px] font-normal tracking-[.16em] text-muted-foreground">機票降價通知</span></span>
  </Link>;
}
export function Footer() {
  return <footer className="site-width flex flex-col items-center justify-between gap-4 border-t border-border py-7 text-[11px] text-muted-foreground sm:flex-row"><span>© 2026 Flight Price Notifier</span><span className="flex items-center gap-2"><Plane size={12}/> Less searching. More exploring.</span></footer>;
}
