# Deploy the full app to Vercel

Vercel runs Django as a Python serverless function and serves collected static files from its CDN. The same deployment handles the React app and `/api/*`; there is no separate Render service to configure.

## 1. Import the repository

In Vercel, add a project and import `sadiq-mansoor/Spotter-HaulWeather---Weather-aware-truck-routing`. Keep the **Root Directory** at the repository root. Let Vercel detect Django. Do not set an output directory or an API rewrite. The build command in `pyproject.toml` installs the frontend dependencies and builds React before Vercel collects Django's static files.

## 2. Set project environment variables

Set these for Production, Preview and Development:

| Variable | Value |
| --- | --- |
| `SECRET_KEY` | A long random secret generated in Vercel. |
| `PRODUCTION` | `1` |

For a custom domain, set `ALLOWED_HOSTS` to include that hostname. Vercel deployment hostnames ending in `.vercel.app` are allowed automatically. `PRODUCTION=1` enables Django's HTTPS redirect and secure cookie settings.

## 3. Deploy and verify

Deploy from Vercel. Check `https://<deployment-host>/api/health/`, then open the homepage and run **Replay Front Range storm**. Also submit a live trip to verify the geocoding, OSRM and Open-Meteo providers.

Vercel's Python runtime is serverless and scales down between requests. This app has no database by design; its short-lived route handles and weather forecasts use Django's in-memory cache. A cold start or a different function instance can expire those handles, in which case compare the trip again. Persistent multi-instance handles would require a shared external cache.

## Local development

No Vercel environment variables are needed locally. The existing Vite dev proxy sends `/api` requests to Django on `127.0.0.1:8000`. See the root README for the Docker and Python startup commands.
