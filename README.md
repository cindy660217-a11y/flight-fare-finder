# Pixel-Perfect Screenshot

Implement exactly the screenshot and nothing else

This project was built with [Lovable](https://lovable.dev).

## Build with Lovable

Continue developing this project in the [Lovable editor](https://lovable.dev/projects/2e0a0dd8-e08e-4416-81a6-f6e79cbe6043).

- **Ship faster**: describe what you want to build and Lovable handles the code.
- **Stay in sync**: every change made in Lovable is committed straight to this repository.
- **Full ownership**: this code is yours. Push to `main` on GitHub and your changes sync back into Lovable, ready for your next prompt.

## Development

Prefer working locally? You need Node.js and npm — [install with nvm](https://github.com/nvm-sh/nvm#installing-and-updating).

```sh
git clone <this-repository-url>
cd <repository-name>
npm i
npm run dev
```

## Environment variables

Sign-up and sign-in use the project's own Supabase project. All values are browser-safe and are read at build time:

| Variable | Value |
| --- | --- |
| `VITE_SUPABASE_URL` | Supabase project URL |
| `VITE_SUPABASE_PUBLISHABLE_KEY` | Supabase publishable key (`sb_publishable_...`) |
| `VITE_API_URL` | Subscription API (AWS API Gateway) |

They are set in `.env` for local development. `VITE_API_URL` is read from `.env` in Vercel builds too. Add the two Supabase variables in Vercel under Project Settings → Environment Variables, then redeploy. Never use a secret or `service_role` key here.

## Build and deploy

`npm run build` writes a static single-page app to `dist/`. `vercel.json` sends every path that is not a file to `index.html`, so deep links such as `/app` are handled by React Router in the browser.
