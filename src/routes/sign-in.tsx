import { createFileRoute } from '@tanstack/react-router';
import { AuthPage } from '@/components/auth-page';
export const Route = createFileRoute('/sign-in')({ head: () => ({ meta: [
  { title: 'Sign in / 登入 — Flight Price Notifier' }, { name: 'description', content: 'Sign in to Flight Price Notifier and prepare for your next adventure.' },
  { property: 'og:title', content: 'Sign in — Flight Price Notifier' }, { property: 'og:description', content: 'Your next adventure starts here. 登入機票降價通知。' },
  { property: 'og:type', content: 'website' }, { name: 'twitter:card', content: 'summary_large_image' },
] }), component: SignIn });
function SignIn() { return <AuthPage mode="sign-in"/>; }
