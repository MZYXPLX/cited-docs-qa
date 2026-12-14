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

## Deploying to Vercel

Set the project's root directory to `frontend` and add `NEXT_PUBLIC_API_URL` with the API's public address (for example `https://your-api.onrender.com`). Leave `NEXT_PUBLIC_USE_MOCKS` unset. Both are read when the site is built, so redeploy after changing either.

The API must list the site's address in its `CORS_ORIGINS`. Vercel tells Next the site's own address, which the share image's link needs; on another host, set `metadataBase` in `app/layout.tsx`.

The build fetches the fonts, and the share image in `app/opengraph-image.tsx`, from Google Fonts, so it needs a network connection.
