# Deploy on Vercel

The repository contains the web interface, a Python function and `vercel.json`. It is prepared for a first deployment. Local tests do not replace the first hosted build and smoke test. Nothing has been published automatically.

## Cost

Use a personal **Hobby** account and Vercel's supplied `.vercel.app` address. Do not select a Pro trial, add a paid integration or buy a domain for this setup. The app has no model API, hosted database or storage subscription.

Vercel's [Hobby plan](https://vercel.com/docs/plans/hobby) is free within its usage allowances. Exceeding an allowance can suspend the affected feature until it resets. Its [terms](https://vercel.com/legal/terms) restrict Hobby to personal or non-commercial use. This configuration is for a personal portfolio project, not a promise of unlimited free hosting. These plan details were checked on December 4, 2026.

## Publish from your GitHub repository

1. Publish the project to a GitHub repository you control. Keep `.venv`, `wheelhouse`, `runs`, `.release-work`, `.recording`, `local-scenarios`, `.vercel`, generated `public` and `dist` out of the commit.
2. Sign in to Vercel and confirm the account is on **Hobby**.
3. Choose **Add New → Project**, then import your repository.
4. Keep **Root Directory** at the repository root and **Framework Preset** set to **Other**.
5. The checked-in configuration sets **Build Command** to `node scripts/build_web.cjs` and **Output Directory** to `public`. The install command is empty because the web frontend needs no npm dependencies.
6. Keep `.python-version` set to `3.12`. No environment variables or secrets are required.
7. Select **Deploy**. Read the build result before treating the site as live.
8. Open the assigned production `.vercel.app` address and complete the checks below.

The Python runtime bundles `api/run.py` and the `agent_rehearsal` package. The [file-based function documentation](https://vercel.com/docs/functions/runtimes/python/api-directory) describes the `handler` entry point used here. The [Python runtime documentation](https://vercel.com/docs/functions/runtimes/python) lists supported versions and bundling behavior.

## First deployment checks

- Open `/api/run` directly. It should return JSON containing the order and research cases.
- Run the order comparison. Expect one pass and two failures.
- Select only `working` and run again. Expect one pass and no failures.
- Run the research comparison. Expect one pass and two failures.
- Edit the JSON case, change the requested item and its expected update, then confirm that the saved records reflect the edit.
- Download a run, extract the ZIP and open `report.html`. Check that the SQLite files and input case are included.
- Check the site on a phone and confirm that a logged-out visitor can access the production URL.

The public URL has not been tested until these checks run against that URL. The repository includes `reports/web-checks.json` for the local browser checks.

## Local preview and build

```powershell
.\.venv\Scripts\python.exe scripts\serve_web.py
node scripts\build_web.cjs
```

The preview serves [localhost:8080](http://127.0.0.1:8080) and calls the same Python handler. The build copies `web/index.html`, `app.css`, `app.js` and `favicon.svg` into `public/`.

## Request handling

Each POST accepts at most 32 KB of JSON, 30 records per list, 256 characters per text value and three executions per workflow. Workflow names come from a fixed list. The server cannot import a module or execute Python supplied in a request.

Every request creates its own temporary SQLite files. Reports and databases are packed into an in-memory download before the temporary directory is removed. No results are reused across requests. There is no persistent run history, shared database or account system.

The application does not log case bodies and does not configure analytics. Requests still pass through the hosting provider. Use synthetic or otherwise shareable cases, not private production records.

## If the deployment fails

- **The homepage returns 404:** confirm the root directory, `Other` preset, build command and `public` output directory.
- **`/api/run` returns 404:** check that `api/run.py` was committed and not excluded. Do not select a Python framework preset; this project uses a file-based function.
- **Python import error:** check that `agent_rehearsal`, its scenario files and `report.css` are included. Do not exclude the package in `.vercelignore`.
- **Quota reached:** keep the project on Hobby and wait for the allowance to reset; upgrading is not required for this project.
- **Login page appears for visitors:** review the production deployment's protection settings in Vercel and verify access in a logged-out browser.
- **Function error:** inspect Vercel's function logs. The public response omits internal exception details.

Streamlit Community Cloud is another free Python hosting option, but it would require a Streamlit interface. This release uses Vercel to preserve the custom browser layout. [Streamlit Community Cloud documentation](https://docs.streamlit.io/deploy/streamlit-community-cloud).
