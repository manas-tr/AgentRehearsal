# Release 0.1.1

This release adds a browser interface and a Vercel request handler to the JSON runner. It also simplifies the README and report text. The command-line tool, callable workflow API, pytest example and both domains remain available.

The web interface has been tested locally. The first Vercel deployment still needs its hosted build and smoke test. Follow [DEPLOYMENT.md](DEPLOYMENT.md).

## Before publication

1. Read `README.md` and review `reports/release.json` and `reports/release-checks.txt`.
2. Run `scripts/check.py --pytest` and open both sample HTML reports.
3. Review `docs/demo/agent-rehearsal-demo.mp4` and the screenshot manifest.
4. Confirm that fixtures and evidence contain only the bundled synthetic records.
5. Keep `.venv`, `runs`, `.release-work`, `wheelhouse`, `.recording`, build outputs and personal cases out of Git.
6. Review the MIT license and third-party notices.
7. Create and publish the GitHub repository yourself when ready.

The source archive and wheel can be prepared with `python scripts/package_release.py` after release verification and media capture. The source archive excludes environments, caches and ordinary run databases. The six SQLite files under `reports/demo-0.1.0` are intentional synthetic demonstration evidence and are included so the report links work.

No remote repository, push, hosted deployment or external publication is part of the local build. Git commands are left to the project owner.

## Evidence and limits

The release records contain the observed results from a fresh local copy, an installed wheel and browser checks. The demonstration includes intentionally failing workflows. A failure in those workflows is expected; a failure in the regression suite is not.

No outside engineer trial has been conducted. If a volunteer tries the tool, use only a case they have permission to share, record the command, observed failure and requested improvement, and obtain permission before publishing their comments. Do not describe that trial as completed until it has happened.

The design references are documented in `docs/DESIGN.md`. The project does not copy their product names, logos, assets or claims.
