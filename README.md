# home

Landing page linking out to all of Julien's small projects. Plain static
HTML/CSS, no build step, deployed on Vercel.

- Live projects are listed as cards in [`index.html`](./index.html).
- Full setup process (Vercel + Supabase, from zero) is documented in
  [`SETUP.md`](./SETUP.md).

## Other folders

Not part of the deployed site (excluded via `.vercelignore`):

- [`midi-mqtt/`](./midi-mqtt/) — sends KORG nanoPAD presses to MQTT for Home Assistant.

## Local preview

No build tooling needed — any static file server works:

```bash
npx serve .
```

## Adding a new project to the hub

1. Deploy the new project on Vercel (see `SETUP.md` step 3).
2. Add a card for it in `index.html`, pointing at its `*.vercel.app` URL.
3. Commit and push — Vercel redeploys this page automatically.
