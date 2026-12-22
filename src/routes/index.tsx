import { createFileRoute, Link } from '@tanstack/react-router';
import { ArrowRight, Radar, Mail, CircleCheck, Plane, Bell, ChevronDown, ShieldCheck } from 'lucide-react';
import { Brand, Footer } from '@/components/brand';
import tokyo from '@/assets/tokyo-twilight.asset.json';

export const Route = createFileRoute('/')({
  head: () => ({ meta: [
    { title: 'Flight Price Notifier — 機票降價就通知你' },
    { name: 'description', content: '設定航線與目標價，機票降價就通知你。台北出發，讓下一趟旅行在預算內起飛。' },
    { property: 'og:title', content: 'Flight Price Notifier — Travel more. Spend less.' },
    { property: 'og:description', content: 'Set a route and a target price — we email you when the fare drops.' },
    { property: 'og:type', content: 'website' }, { name: 'twitter:card', content: 'summary_large_image' },
  ] }), component: LandingPage,
});

const features = [
  { icon: Radar, number: '01', title: '盯緊熱門航線', subtitle: 'Always-on route watching', description: '持續監控台北出發的熱門航線（東京、首爾），自動抓最低票價。', detail: 'We watch. You wander.' },
  { icon: Mail, number: '02', title: '達標自動通知', subtitle: 'Target-price email alerts', description: '低於你設定的目標價，就寄 email 提醒你，附上立即訂購連結。', detail: 'The right price, right in your inbox.' },
  { icon: CircleCheck, number: '03', title: '隨時取消', subtitle: 'Cancel anytime', description: '月訂閱制，不想用隨時停，沒有綁約。', detail: 'Your next trip. Your terms.' },
];
function LandingPage() {
  return <div className="overflow-hidden">
    <header className="site-width flex h-[94px] items-center justify-between gap-4 border-b border-border/70">
      <Brand/><nav className="flex items-center gap-8"><a href="#how-it-works" className="hidden text-xs text-muted-foreground transition-colors hover:text-foreground sm:block">How it works / 如何運作</a><Link to="/sign-in" className="primary-button"><span>Sign in / 登入</span><ArrowRight size={14}/></Link></nav>
    </header>
    <main>
      <section className="site-width hero-section grid items-center gap-12 pb-16 pt-16 md:grid-cols-[1.17fr_1fr] md:gap-14 md:pb-20 md:pt-20">
        <div className="reveal">
          <div className="mb-7 inline-flex items-center gap-2 rounded-full border border-primary/25 bg-primary/10 px-3 py-1.5 text-[10px] font-medium tracking-[.06em] text-primary"><span className="h-1.5 w-1.5 rounded-full bg-primary"/> YOUR BUDGET. YOUR NEXT ADVENTURE.</div>
          <p className="mb-4 text-[13px] font-medium tracking-wide text-muted-foreground">Flight Price Notifier</p>
          <h1 className="text-[40px] font-bold leading-[1.4] tracking-[-.035em] sm:text-[47px] lg:text-[51px]">設定航線與目標價，<br/><span className="text-primary">機票降價</span>就通知你<span className="text-primary">。</span></h1>
          <p className="mt-5 max-w-[400px] text-[15px] leading-7 text-muted-foreground">Set a route and a target price —<br className="hidden sm:block"/> we email you when the fare drops.</p>
          <p className="mt-5 text-[13px] leading-7 text-muted-foreground">不用每天刷機票，讓好價格自己來找你。<br/>下一趟旅行，從你的預算出發。</p>
          <div className="mt-8 flex flex-wrap items-center gap-5"><Link to="/sign-up" className="primary-button !px-6 !py-3.5">開始你的下一趟旅行<ArrowRight size={15}/></Link><a href="#how-it-works" className="flex items-center gap-2 text-xs text-muted-foreground hover:text-foreground">了解更多<ChevronDown size={14}/></a></div>
          <div className="mt-5 flex items-center gap-2 text-[10px] text-muted-foreground"><ShieldCheck size={13}/><span>只為好價格出發 · 不綁約，隨時取消</span></div>
        </div>
        <div className="reveal relative" style={{ animationDelay: '.12s' }}>
          <div className="travel-panel"><img className="travel-image" src={tokyo.url} alt="Tokyo Tower glowing against a violet twilight skyline" fetchPriority="high"/><div className="absolute left-5 top-5 z-10 rounded-full border border-foreground/20 bg-background/25 px-3 py-1.5 text-[10px] backdrop-blur-md">A LITTLE CLOSER TO YOUR NEXT TRIP</div><div className="travel-caption"><div className="mb-2 flex items-center gap-2 text-[11px] text-foreground/80"><span className="h-1.5 w-1.5 rounded-full bg-primary"/> YOUR NEXT DESTINATION</div><div className="flex items-end justify-between"><div><p className="text-[30px] font-semibold tracking-tight">Tokyo, Japan</p><p className="mt-1 text-xs text-foreground/70">東京，日本 · 值得期待的下一站</p></div><span className="mb-1 flex h-9 w-9 items-center justify-center rounded-full border border-foreground/30"><Plane size={16}/></span></div></div></div>
          <div className="absolute -bottom-5 left-5 right-5 z-20 flex items-center gap-3 rounded-xl border border-border bg-card px-4 py-3.5 shadow-xl"><span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary/15 text-primary"><Bell size={18}/></span><div className="min-w-0 flex-1"><p className="text-xs font-medium">少一點搜尋，多一點期待。</p><p className="mt-1 text-[10px] text-muted-foreground">Let the perfect fare come to you.</p></div><span className="h-1.5 w-1.5 shrink-0 rounded-full bg-primary"/></div>
        </div>
      </section>
      <div className="site-width flex flex-wrap items-center justify-center gap-x-7 gap-y-4 border-y border-border/70 py-5 text-[11px] text-muted-foreground"><span className="text-[10px] tracking-wider">從台北，飛向更多可能</span><div className="flex items-center gap-3"><span className="font-semibold text-foreground">TPE</span><span className="w-8 border-t border-dashed border-muted-foreground/50"/><Plane size={13} className="text-primary"/><span className="w-8 border-t border-dashed border-muted-foreground/50"/><span>東京 <span className="text-foreground">TYO</span></span><span className="text-border">/</span><span>首爾 <span className="text-foreground">SEL</span></span></div><span className="hidden text-[10px] md:block">Popular routes. Smarter travel.</span></div>
      <section id="how-it-works" className="site-width pb-16 pt-16">
        <div className="mb-8 text-center"><p className="mb-3 text-[10px] font-medium tracking-[.18em] text-primary">LESS SEARCHING. MORE EXPLORING.</p><h2 className="text-[27px] font-semibold tracking-tight">你的旅行值得，<span className="text-muted-foreground">更好的價格。</span></h2><p className="mt-3 text-xs text-muted-foreground">把找便宜機票的時間，留給規劃美好旅程。</p></div>
        <div className="grid gap-4 md:grid-cols-3">{features.map(({icon: Icon, ...feature}) => <article key={feature.number} className="feature-card"><div className="mb-6 flex items-center justify-between"><span className="flex h-10 w-10 items-center justify-center rounded-xl border border-primary/20 bg-primary/10 text-primary"><Icon size={20} strokeWidth={1.6}/></span><span className="font-mono text-[10px] text-muted-foreground/60">{feature.number}</span></div><h3 className="text-lg font-semibold">{feature.title}</h3><p className="mt-1 text-[10px] text-primary">{feature.subtitle}</p><p className="mb-6 mt-4 text-[12px] leading-[1.9] text-muted-foreground">{feature.description}</p><p className="border-t border-border pt-4 text-[10px] text-muted-foreground">{feature.detail}</p></article>)}</div>
        <p className="mt-8 text-center text-[10px] text-muted-foreground">航線追蹤與通知功能即將上線。先建立帳號，準備迎接下一趟旅程。</p>
      </section>
    </main><Footer/>
  </div>;
}
