# Cited Docs front end

Next.js. It reads all its data through `lib/api`.

```sh
npm install
npm run dev     # http://localhost:3000, on invented sample data
npm run lint
npm run typecheck
npm run build
```

## Settings

| Variable | Does |
|---|---|
| `NEXT_PUBLIC_API_URL` | Address of the API, without a trailing slash. `http://localhost:8000` if unset. |
| `NEXT_PUBLIC_USE_MOCKS` | `1` shows invented sample data and calls no API. `.env.development` sets it for `npm run dev` only. |

To use a local API with `npm run dev`, set `NEXT_PUBLIC_USE_MOCKS=0` in `frontend/.env.local`.

## Deploying to Netlify

`netlify.toml` at the repository root holds the settings: this folder, the build command, the Node version and, for production builds, `NEXT_PUBLIC_API_URL` (`https://cited-docs-qa-api.onrender.com`). Leave `NEXT_PUBLIC_USE_MOCKS` unset. Values are read when the site is built, so redeploy after changing one.

The API must list the site's address, `https://cited-docs-qa.netlify.app`, in its `CORS_ORIGINS`. The share image's link needs that address too: Netlify gives it to the build as `URL`, which `app/layout.tsx` reads. On another host, set `URL` when building.

The build fetches the fonts, and the share image in `app/opengraph-image.tsx`, from Google Fonts, so it needs a network connection.
