# Report design

The visual references are [Scope](https://www.tryscope.com/) and [HydraDB](https://hydradb.com/). The report uses a warm paper background, a serif scenario title, compact monospaced record labels, thin dividers and a limited orange accent. Red and green identify observed outcomes and are paired with explicit PASS/FAIL text.

The report shows expected and saved records. Navigation downloads JSON or text. Native disclosure controls show complete snapshots and run metadata.

The web runner uses the same colors and type choices. Its form selects a case and workflow, and its editor accepts JSON. Results appear only after the server completes a run. The download contains that run's input, reports and SQLite files.

`agent_rehearsal/report.css` is the source stylesheet. It is embedded into each standalone report. The layout uses three columns on desktop, one on smaller screens, keyboard-visible focus states, a skip link, reduced-motion support and print styles. Fonts use the browser's installed Georgia, Segoe UI and Consolas fallbacks; no font download is needed.

The references informed the visual direction. Their names, marks, assets and product copy are not included in the report.
