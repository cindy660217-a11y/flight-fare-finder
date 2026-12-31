<!-- LOVABLE:BEGIN -->
> [!IMPORTANT]
> This project is connected to [Lovable](https://lovable.dev). Avoid rewriting
> published git history — force pushing, or rebasing/amending/squashing commits
> that are already pushed — as it rewrites history on Lovable's side and the
> user will likely lose their project history.
>
> Commits you push to the connected branch sync back to Lovable and show up in
> the editor, so keep the branch in a working state.

## What Lovable manages

Rules outside this block are the project's own. Change the pieces below in
Lovable, not by hand. With the [Lovable MCP](https://mcp.lovable.dev)
connected, `send_message` asks Lovable to do it; otherwise ask the user to
use the editor.

- **Database.** Do not add or edit `supabase/migrations/` or `drizzle/`.
  Ask Lovable to change the schema.
- **Generated files.** Do not edit a file whose header says it is automatically
  generated.
- **AI gateway.** Keep model calls on Lovable's gateway, and keep
  `LOVABLE_API_KEY` out of browser code.
- **Connectors.** Lovable provides native connectors. `list_connectors` shows
  which are enabled; `get_connector_setup_url` only returns the dashboard link. When a
  connector is enabled, calls go through the connector gateway and need
  `LOVABLE_API_KEY`. When Lovable does not provide one, users can bring their
  own key and store it in Secrets.
- **Secrets.** Lovable manages them. Do not put secret values in the repo.
<!-- LOVABLE:END -->

## Project rules override the course skills
- `.claude/skills/` holds unmodified copies of the course skills and is overwritten when they are re-synced. Do not record project decisions there. Where a course skill conflicts with this file or `docs/`, this file and `docs/` win.
- Every user-facing API endpoint must verify the Supabase login and take the user's email from the verified identity, never from request parameters. Read `docs/subscription-api-auth.md` before building or verifying M1 or any later API; its acceptance tests are part of the M1 checklist.
- The M2 skills refer to an `ecpay` skill (guides and `test-vectors/`). Its license forbids redistribution and this repository is public, so it is git-ignored; never commit it. If it is missing when you work on payments, run `git clone --depth 1 https://github.com/ECPay/ECPay-API-Skill .claude/skills/ecpay`.

## Project architecture
- This is a static Vite + React single-page app hosted on Vercel. Routing is client-side with React Router (`src/router.tsx`); do not add SSR, server functions, or a server runtime.
- The backend is the owner's own Supabase project (`brizxqlfhrnzgmzedetj`), configured only through `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY`. Do not enable or reconnect Lovable's built-in backend.
- Supabase Auth handles email/password accounts only through auth.users; do not create custom tables or RPCs, because later application data belongs to AWS.
- Use the browser client in `src/integrations/supabase/client.ts` and validate account identity with getUser; session persistence is managed by the auth SDK.
