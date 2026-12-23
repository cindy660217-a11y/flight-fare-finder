import { Link } from 'react-router';
import { ArrowRight, Radar, Mail, CircleCheck, Plane, Bell, ChevronDown, ShieldCheck } from 'lucide-react';
import { Brand, Footer } from '@/components/brand';
import { FocusTraveller, type TravellerName } from '@/components/travellers';
import crowd from '@/assets/travellers/crowd.webp';
import { usePageMeta } from '@/hooks/use-page-meta';


const features: { icon: typeof Radar; number: string; title: string; subtitle: string; description: string; detail: string; traveller: TravellerName; ink: string }[] = [
  { icon: Radar, number: '01', title: '盯緊熱門航線', subtitle: 'Always-on route watching', description: '持續監控台北出發的熱門航線（東京、首爾、倫敦），自動抓最低票價。', detail: 'We watch. You wander.', traveller: 'phone', ink: 'text-leaf' },
  { icon: Mail, number: '02', title: '達標自動通知', subtitle: 'Target-price email alerts', description: '低於你設定的目標價，就寄 email 提醒你，附上立即訂購連結。', detail: 'The right price, right in your inbox.', traveller: 'skirt', ink: 'text-cobalt' },
  { icon: CircleCheck, number: '03', title: '隨時取消', subtitle: 'Cancel anytime', description: '月訂閱制，不想用隨時停，沒有綁約。', detail: 'Your next trip. Your terms.', traveller: 'raincoat', ink: 'text-primary' },
];
const meta = {
  title: 'Flight Price Notifier — 機票降價就通知你',
  description: '設定航線與目標價，機票降價就通知你。台北出發，讓下一趟旅行在預算內起飛。',
  ogTitle: 'Flight Price Notifier — Travel more. Spend less.',
  ogDescription: 'Set a route and a target price — we email you when the fare drops.',
};
export function LandingPage() {
  usePageMeta(meta);
  return <div className="overflow-hidden">
    <header className="site-width flex h-[94px] items-center justify-between gap-4 border-b border-border/70">
      <Brand/><nav className="flex items-center gap-8"><a href="#how-it-works" className="hidden text-[13px] text-muted-foreground transition-colors hover:text-foreground sm:block">How it works / 如何運作</a><Link to="/sign-in" className="primary-button"><span>Sign in / 登入</span><ArrowRight size={14}/></Link></nav>
    </header>
    <main>
      <section className="site-width grid items-start gap-12 pb-16 pt-14 md:grid-cols-[1.17fr_1fr] md:gap-14 md:pb-20 md:pt-20">
        <div className="reveal md:pt-10 lg:pt-20">
          <div className="mb-7 inline-flex items-center gap-2 text-[11px] font-medium tracking-[.06em] text-primary"><span className="h-1.5 w-1.5 rounded-full bg-primary"/> YOUR BUDGET. YOUR NEXT ADVENTURE.</div>
          <p className="mb-4 text-[13px] font-medium tracking-wide text-muted-foreground">Flight Price Notifier</p>
          <h1 className="text-[33px] font-bold leading-[1.4] sm:text-[44px] md:text-[38px] lg:text-[52px]">設定航線與目標價，<br/><span className="text-primary">機票降價</span>就通知你<span className="text-primary">。</span></h1>
          <p className="mt-5 max-w-[400px] text-[15px] leading-7 text-muted-foreground">Set a route and a target price —<br className="hidden sm:block"/> we email you when the fare drops.</p>
          <p className="mt-5 text-sm leading-7 text-muted-foreground">不用每天刷機票，讓好價格自己來找你。<br/>下一趟旅行，從你的預算出發。</p>
          <div className="mt-8 flex flex-wrap items-center gap-5"><Link to="/sign-up" className="primary-button !px-6 !py-3.5">開始你的下一趟旅行<ArrowRight size={15}/></Link><a href="#how-it-works" className="flex items-center gap-2 text-[13px] text-muted-foreground hover:text-foreground">了解更多<ChevronDown size={14}/></a></div>
          <div className="mt-5 flex items-center gap-2 text-xs text-muted-foreground"><ShieldCheck size={13}/><span>只為好價格出發 · 不綁約，隨時取消</span></div>
        </div>
        <div className="reveal relative" style={{ animationDelay: '.12s' }}>
          <div className="crowd"><img src={crowd} alt="Watercolour travellers with luggage scattered across pale paper, a plane's soft shadow passing over them" width={1400} height={1400} fetchPriority="high"/></div>
          <p className="text-[11px] font-medium tracking-[.06em] text-muted-foreground">A LITTLE CLOSER TO YOUR NEXT TRIP</p>
          <div className="mt-3 flex items-end justify-between gap-4"><div><p className="flex items-center gap-2 text-[11px] text-muted-foreground"><span className="h-1.5 w-1.5 rounded-full bg-cobalt"/> YOUR NEXT DESTINATION</p><p className="mt-1 font-display text-[32px] font-bold leading-tight">Tokyo, Japan</p><p className="mt-1 text-[13px] text-muted-foreground">東京，日本 · 值得期待的下一站</p></div><span className="mb-1 flex h-10 w-10 shrink-0 items-center justify-center rounded-full border-2 border-foreground"><Plane size={17}/></span></div>
          <div className="mt-5 flex items-center gap-3 border-t border-border pt-4"><Bell size={19} className="shrink-0 text-cobalt"/><div className="min-w-0 flex-1"><p className="text-[13px] font-medium">少一點搜尋，多一點期待。</p><p className="mt-0.5 text-xs text-muted-foreground">Let the perfect fare come to you.</p></div><span className="h-1.5 w-1.5 shrink-0 rounded-full bg-cobalt"/></div>
        </div>
      </section>
      <div className="site-width flex flex-wrap items-center justify-center gap-x-7 gap-y-4 border-y border-border/70 py-5 text-[13px] text-muted-foreground"><span className="text-xs">從台北，飛向更多可能</span><div className="flex items-center gap-3"><span className="font-semibold text-foreground">TPE</span><span className="w-8 border-t border-dashed border-muted-foreground/50"/><Plane size={13} className="text-primary"/><span className="w-8 border-t border-dashed border-muted-foreground/50"/><span>東京 <span className="text-foreground">TYO</span></span><span aria-hidden="true">/</span><span>首爾 <span className="text-foreground">SEL</span></span><span aria-hidden="true">/</span><span>倫敦 <span className="text-foreground">LON</span></span></div><span className="hidden text-xs md:block">Popular routes. Smarter travel.</span></div>
      <section id="how-it-works" className="site-width pb-20 pt-20">
        <div className="mb-8 text-center"><p className="mb-3 text-[11px] font-medium tracking-[.12em] text-primary">LESS SEARCHING. MORE EXPLORING.</p><h2 className="text-[27px] font-bold sm:text-[34px]">你的旅行值得，<span className="text-muted-foreground">更好的價格。</span></h2><p className="mt-3 text-sm text-muted-foreground">把找便宜機票的時間，留給規劃美好旅程。</p></div>
        <div className="feature-grid grid gap-14 md:grid-cols-3 md:gap-10">{features.map(({icon: Icon, ...feature}) => <article key={feature.number} className="feature-card"><div className="flex items-end justify-between border-b border-border pr-1"><FocusTraveller name={feature.traveller}/><span className="flex flex-col items-end gap-3 pb-4"><Icon size={24} strokeWidth={1.7} className={feature.ink}/><span className="text-xs tabular-nums text-muted-foreground">{feature.number}</span></span></div><h3 className="mt-5 text-[23px] font-bold">{feature.title}</h3><p className={`mt-1 text-xs font-medium ${feature.ink}`}>{feature.subtitle}</p><p className="mb-4 mt-4 text-sm leading-[1.9]">{feature.description}</p><p className="text-xs text-muted-foreground">{feature.detail}</p></article>)}</div>
        <p className="mt-14 text-center text-xs text-muted-foreground">建立帳號、選擇航線並設定目標價，就能開始追蹤。</p>
      </section>
    </main><Footer/>
  </div>;
}
