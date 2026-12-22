import { createFileRoute } from '@tanstack/react-router';
import { AuthPage } from '@/components/auth-page';
export const Route = createFileRoute('/sign-up')({ head: () => ({ meta: [
  { title: 'Create account / 註冊 — Flight Price Notifier' }, { name: 'description', content: 'Create your Flight Price Notifier account. Less searching, more exploring.' },
  { property: 'og:title', content: 'Create account — Flight Price Notifier' }, { property: 'og:description', content: '建立帳號，準備迎接下一趟旅程。' },
  { property: 'og:type', content: 'website' }, { name: 'twitter:card', content: 'summary_large_image' },
] }), component: SignUp });
function SignUp() { return <AuthPage mode="sign-up"/>; }
