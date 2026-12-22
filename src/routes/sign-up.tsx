import { AuthPage } from '@/components/auth-page';
import { usePageMeta } from '@/hooks/use-page-meta';
const meta = {
  title: 'Create account / 註冊 — Flight Price Notifier',
  description: 'Create your Flight Price Notifier account. Less searching, more exploring.',
  ogTitle: 'Create account — Flight Price Notifier',
  ogDescription: '建立帳號，準備迎接下一趟旅程。',
};
export function SignUp() {
  usePageMeta(meta); return <AuthPage mode="sign-up"/>; }
