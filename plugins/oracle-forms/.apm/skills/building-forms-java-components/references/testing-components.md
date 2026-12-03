# Testing a component

| Layer | How | Verified |
|---|---|---|
| Drawing | `build_component.py` renders every `preview.cases` entry headless to a PNG and prints `describe()` per row | yes, 2026-12-03 |
| Load | FSAL log (`launch_fsal.py` output) shows `Downloading archive file <jar>`; no FRM-92xxx "class not found" | yes |
| What the form set | Test-mode trace line, e.g. FEL `STAGES Draft\|Submitted\|Decision = current\|todo\|todo`; a scenario `expect` can match it | written, not yet in a scenario |
| What it shows | `GET_CUSTOM_PROPERTY(item, 1, 'DESCRIPTION')`; accessible description set on every change | written, not verified with the accessibility driver |
| Look in the app | Screenshot (host: owner's screenshot 2026-12-03; container: SikuliX anchor of the bar) | host yes; container not verified |
| Events | Click a stage: the status line explains it (FEL) | to verify |

Test with the trace and the database, not pixels; use an anchor image only to show the bar is drawn.
