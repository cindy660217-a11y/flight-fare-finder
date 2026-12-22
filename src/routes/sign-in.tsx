import { AuthPage } from '@/components/auth-page';
import { usePageMeta } from '@/hooks/use-page-meta';
const meta = {
  title: 'Sign in / 登入 — Flight Price Notifier',
  description: 'Sign in to Flight Price Notifier and prepare for your next adventure.',
  ogTitle: 'Sign in — Flight Price Notifier',
  ogDescription: 'Your next adventure starts here. 登入機票降價通知。',
};
export function SignIn() {
  usePageMeta(meta); return <AuthPage mode="sign-in"/>; }
