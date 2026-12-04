# Reproduce the demonstration

The recorded file is `docs/demo/agent-rehearsal-demo.mp4`. It is a silent browser recording with captions, showing generated reports and selected lines from executed commands. Full command output and exit codes are saved in `reports/demo-0.1.0/commands.json`. The terminal page is a view of that captured output, not a live terminal session.

## Sequence

The published recording is 86.56 seconds. The timings below describe the planned 75 seconds of viewing; browser navigation and recording startup add the remaining time.

| Time | View |
| --- | --- |
| 0–10 seconds | Request to cancel the Desk lamp and preserve the other items |
| 10–20 seconds | All three workflows return the same success reply |
| 20–32 seconds | Overbroad cancellation and its two unintended changes |
| 32–42 seconds | Claimed success without the requested cancellation |
| 42–54 seconds | Working command exits 0; broken command exits 1 |
| 54–65 seconds | The same runner detects duplicate results and wrong model identifiers |
| 65–75 seconds | Order comparison and the JSON-to-report sequence |

## Generate new reports

From the project root:

```powershell
.\.venv\Scripts\python.exe scripts\build_demo.py --output runs\demo-capture
```

The output directory must not already exist. The script actually executes all workflows and asserts the expected pass/fail pattern before saving the reports. The committed sample uses `reports/demo-0.1.0` as its output directory.

## Capture screenshots and video

The application itself does not need Node or a browser installation. Recreating the media requires Node, the pinned Playwright package, Chromium and FFmpeg on PATH. These tools are free; their initial installation needs internet access.

```powershell
npm.cmd install
npx.cmd playwright install chromium
npm.cmd run screenshots
npm.cmd run record
```

The capture script reads `reports/demo-0.1.0`. It checks both reports and their database links, opens snapshot details, verifies mobile width, and records with browser networking disabled. `record` takes about 75 seconds plus encoding time. It replaces the generated screenshots and recording in `docs/`; original workflow evidence is not changed.

The screenshot manifest records the viewport, browser version and checks. Recording metadata is saved in `docs/demo/recording.json`. Desktop captures use 1440 × 1000; the mobile capture uses 390 × 844.

## Manual presentation

Run the order demo, open its HTML report, and point out the identical replies. Compare the requested item with the two unrequested ones. Run `--workflow working`, then `--workflow overbroad`, reading `$LASTEXITCODE` immediately after each command. Finish with the research demo and explain that it stores synthetic labels rather than running a model.
