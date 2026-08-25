# Setup: hub + Vercel + Supabase

This documents how the whole "home for small projects" setup is wired
together, and how to reproduce or extend it. Written for zero prior
Vercel/Supabase experience.

## Architecture

```
                    ┌─────────────────────┐
                    │   home (this repo)   │   → home-<you>.vercel.app
                    │   static landing page │
                    └──────────┬───────────┘
                               │ links out to
              ┌────────────────┼────────────────┐
              ▼                                  ▼
    ┌───────────────────┐              ┌───────────────────┐
    │      sipper         │              │      pourpal        │
    │  Vite + React        │              │  Create React App    │
    │  → sipper.vercel.app │              │  → pourpal.vercel.app│
    │  DB: Supabase        │              │  DB: Firebase/Firestore│
    └───────────────────┘              └───────────────────┘
```

Each project is its **own Vercel project with its own repo and its own
URL** — the hub is just a page of links, not a proxy or a monorepo. This
is the simplest model and the easiest to extend: every new small project
is "make a repo, import it to Vercel, add a card to the hub."

Decisions this setup is based on:
- Pourpal keeps its existing Firebase/Firestore backend — not migrated.
- Supabase is used for Sipper and for future projects that need a database.
- No custom domain yet — everything lives on free `*.vercel.app` URLs.
  Adding a domain later (see Part E) doesn't require changing anything else.

---

## Part A — Vercel (hosting)

Vercel builds and hosts a frontend project straight from a GitHub repo:
every push to `main` redeploys automatically, and every pull request gets
its own preview URL. Free (Hobby) tier covers everything here.

### A1. Create your account

1. Go to https://vercel.com/signup.
2. Choose **Continue with GitHub** and authorize it. This is the easiest
   path since all three projects already live on GitHub — Vercel will be
   able to list your repos directly.

### A2. Import each project

Do this once per project (hub, sipper, pourpal). In the Vercel dashboard:

1. Click **Add New… → Project**.
2. Pick the repo from the list (authorize Vercel's GitHub App for that
   repo, or all repos, if prompted).
3. Vercel auto-detects the framework from `package.json`. Check the
   guessed settings before deploying:

   | Repo | Framework preset | Build command | Output dir |
   |---|---|---|---|
   | `home` | Other / static | *(none)* | `.` |
   | `sipper` | Vite | `npm run build` | `dist` |
   | `pourpal` | Create React App | `npm run build` | `build` |

   These are Vercel's own defaults for each framework, so you usually
   don't need to touch anything here.
4. **Environment variables** — expand that section before deploying if the
   project needs them: pourpal does (A3), and sipper does too now that its
   schedule is Supabase-backed (B4). Skip for `home`.
5. Click **Deploy**. First deploy takes ~1 minute. You'll land on a
   `<project>-<random>.vercel.app` URL — rename it under
   **Settings → Domains** to the clean `<project>.vercel.app` form.

From then on, every `git push` to `main` auto-redeploys that project. No
CLI needed for normal use.

### A3. Pourpal's environment variables

Pourpal reads Firebase config from `REACT_APP_*` env vars (see its local
`.env`). Add the same keys in Vercel under
**Project → Settings → Environment Variables** (values from your existing
Firebase console, or copy them out of your local `.env` — never commit
that file):

```
REACT_APP_FIREBASE_API_KEY
REACT_APP_FIREBASE_AUTH_DOMAIN
REACT_APP_FIREBASE_PROJECT_ID
REACT_APP_FIREBASE_STORAGE_BUCKET
REACT_APP_FIREBASE_MESSAGING_SENDER_ID
REACT_APP_FIREBASE_APP_ID
```

Set each for **Production, Preview, and Development**, then redeploy
(**Deployments → ⋯ → Redeploy**) so the build picks them up.

### A4. Optional: Vercel CLI

Not required for the dashboard-import flow above, but handy for
one-off preview deploys from your terminal:

```bash
npm i -g vercel
vercel login
```

Run inside a project folder to link + deploy it manually:

```bash
vercel        # creates a preview deployment
vercel --prod # promotes to the production URL
```

---

## Part B — Supabase (database)

Supabase gives you a hosted Postgres database plus auto-generated APIs,
auth, and storage. Free tier: 500MB database, pauses a project after 1
week with no traffic (a visit wakes it back up in a few seconds).

### B1. Create your account + project

1. Go to https://supabase.com/dashboard and sign up (GitHub OAuth again
   is the easy path).
2. **New Project** → pick an organization (it creates a personal one by
   default), name it something like `home-projects` (this one project can
   serve every small app — see B2), pick a region close to you, and set a
   **database password**.
   - Save that password in your password manager. It's a real credential
     — Supabase only shows it once, and you'll need it if you ever
     connect a raw Postgres client instead of the JS SDK.
3. Wait ~2 minutes for provisioning.

### B2. One Supabase project is enough for now

You don't need a separate Supabase project per small app — one free
project can hold every app's tables. Right now that's simple: Sipper is
the only app using it (Pourpal stays on Firebase), so its `schedule`
table just lives in the default `public` schema. Nothing to namespace yet.

If a second app starts using this same Supabase project later, keep them
apart with a **Postgres schema** per app (a namespace inside one
database) instead of letting both write into `public` — e.g.
`create schema nextapp;` in the SQL Editor, then point that app's client
at it with `createClient(url, key, { db: { schema: "nextapp" } })`. Only
reach for a fully separate Supabase *project* per app if one outgrows the
free tier or needs isolated access control.

### B3. Get your API credentials

**Project Settings → API** gives you:
- **Project URL** — `https://<ref>.supabase.co`
- **anon public key** — safe to expose in frontend code; access is
  restricted by Row Level Security (RLS) policies you define per table,
  not by keeping this key secret.

These are the only two values a frontend needs.

### B4. Sipper is already wired up — finish the connection

Sipper's cocktail/mocktail schedule used to be a hardcoded array in
`src/data.js`. It's now fetched from a `schedule` table in Supabase, so
next year's lineup (or a recipe fix) is an edit in the Supabase dashboard,
not a code change. The code side is done:

- `@supabase/supabase-js` is installed.
- `src/lib/supabaseClient.js` builds the client from env vars, and fails
  gracefully (a message in the UI, not a blank screen) if they're missing.
- `src/hooks/useSchedule.js` fetches the table on load.
- `supabase/schedule.sql` creates the table (RLS enabled, public read-only)
  and seeds it with the original 13-week lineup.

What's left is connecting it to your actual project, once B1 is done:

1. **Run the migration** — open your Supabase project's **SQL Editor →
   New query**, paste in the contents of `sipper/supabase/schedule.sql`,
   and run it. Creates the table and inserts all 26 rows.
2. **Set local env vars** — in the `sipper` repo, copy `.env.example` to
   `.env.local` and fill in the two values from B3:
   ```
   VITE_SUPABASE_URL=https://<ref>.supabase.co
   VITE_SUPABASE_ANON_KEY=<anon-public-key>
   ```
   `.env.local` is already git-ignored — it never gets committed.
3. **Check it locally** — `npm run dev` in `sipper` should now render the
   schedule from the database instead of the "Supabase isn't configured"
   message.
4. **Set the same two vars in Vercel** — Project → Settings →
   Environment Variables, for Production, Preview, and Development — then
   redeploy (Part A2/A3) so the live build has them.

> Vite only exposes env vars prefixed `VITE_` to client code. Create
> React App (pourpal, if it ever moves off Firebase) uses `REACT_APP_`
> instead.

For the *next* project that needs Supabase, the pattern is the same:
`npm install @supabase/supabase-js`, a `supabaseClient.js`, a `.env.local`
with its own project's URL/key (or the same ones, if it shares this
Supabase project — see B2), and the matching Environment Variables in
Vercel.

---

## Part C — Wire the hub to real URLs

`index.html` in this repo ships with placeholder links
(`sipper.vercel.app`, `pourpal.vercel.app`). Once A2 gives you the real
URLs:

1. Confirm they match (rename in Vercel's Domains settings if not).
2. If they don't match, update the `href`s in `index.html`.
3. Commit + push — the hub redeploys automatically.

---

## Part D — Adding the next small project (checklist)

1. `git init` a new repo locally, push to GitHub.
2. Vercel dashboard → **Add New → Project** → import it (Part A2).
3. If it needs a database: create its schema in the shared Supabase
   project (Part B2) and wire the client (Part B4).
4. Add a card for it to `index.html` in this `home` repo, push.

---

## Part E — Later: a custom domain

Not set up yet, but for when you get one:

1. Buy it anywhere (Namecheap, Porkbun, Google Domains successor, etc.).
2. In the **hub** Vercel project → **Settings → Domains**, add the root
   domain (`yourdomain.com`) and follow the DNS records it gives you.
3. Give each other project a subdomain the same way, e.g.
   `sipper.yourdomain.com` as a domain on the *sipper* Vercel project.
4. Update the links in `index.html` to the new subdomains.

Vercel issues and renews HTTPS certificates automatically for every
domain you add — nothing else to configure.

---

## Part F — Later: one URL instead of separate links

The actual original goal: a single URL (e.g. `julien-home.vercel.app`, or
`julien-home.com` once there's a domain) where each project lives as a
section — `julien-home.vercel.app/sipper`, `/pourpal` — rather than
separate `*.vercel.app` links. Deliberately deferred until the individual
projects are deployed and stable, but here's the plan for when it's time:

**No monorepo needed.** Each project keeps deploying independently exactly
as it does now. The hub project adds a `vercel.json` with **rewrites**
that transparently proxy each path to the real deployment:

```json
{
  "rewrites": [
    { "source": "/sipper/:path*", "destination": "https://sipper.vercel.app/:path*" },
    { "source": "/pourpal/:path*", "destination": "https://pourpal.vercel.app/:path*" }
  ]
}
```

A visitor hitting `julien-home.vercel.app/sipper` sees Sipper, served from
the hub's domain — the `sipper.vercel.app` URL never shows.

**The one real change each project needs:** its built assets currently
assume they're served from `/`. Under a subpath they need to know they're
at `/sipper/` instead:
- Sipper (Vite): set `base: "/sipper/"` in `vite.config.js`.
- Pourpal (Create React App): set `"homepage": "/pourpal"` in
  `package.json`.

Everything else — the Supabase wiring, the Firebase config, the
independent Vercel projects and their auto-redeploy-on-push — stays
exactly as already set up.
