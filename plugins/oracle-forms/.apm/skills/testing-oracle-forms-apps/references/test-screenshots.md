# Test screenshots

How to take, keep and clean up screenshots during a UI test. Screenshots are for look and layout and for failure evidence; step-by-step checking uses the trace and SQL ([scenarios.md](scenarios.md)).

## Contents

- [Permission](#permission)
- [Rules](#rules)
- [Commands](#commands)
- [Status](#status)

## Permission

On macOS, `screencapture` (and `java.awt.Robot` screen capture) needs **Screen Recording** permission for the terminal app (System Settings > Privacy & Security > Screen Recording). Without it, `screencapture` fails with "could not create image from display". Granting it is the person's decision; an agent never changes it. Until it is granted, ask the person for a screenshot when the look matters, or use the container runner: its Xvfb screen can always be captured ([container-runner.md](container-runner.md#anchors-and-screenshots)).

## Rules

1. **One folder per run** under `./.test-screenshots/` (git-ignored), named by time and scenario: `.test-screenshots/20261203-0552-01_clerk_submits_request/`.
2. **Capture only what the check needs**: the FSAL window, not the whole screen, and nothing private (other windows, notifications, passwords).
3. **Never claim a file was saved without checking it exists** and is not empty.
4. **Record each step in text** next to the pictures: step, expected, actual, pass or fail (the scenario report already gives this; save it as `report.txt`).
5. **After a pass, delete the run folder.** After a failure or an interrupted run, keep it and give the path in the report.
6. **Never delete anything outside the run folder.** Delete by the exact folder path, never with a wildcard above it.
7. **Afterwards, check that the folder is gone (pass) or still there (failure), and say which.**

No automatic deletion hooks: cleanup is a step of the run, reported like any other.

## Commands

```bash
RUN=.test-screenshots/$(date +%Y%m%d-%H%M)-01_clerk_submits_request
mkdir -p "$RUN"
# Window id of FSAL, then capture that window only (-x: no sound)
WID=$(osascript -e 'tell application "System Events" to get id of window 1 of process "java"' 2>/dev/null)
screencapture -x -l "$WID" "$RUN/step07-saved.png" 2>/dev/null || screencapture -x "$RUN/step07-saved.png"
test -s "$RUN/step07-saved.png" && echo "saved $RUN/step07-saved.png" || echo "NOT saved"
# after a pass
rm -r -- "$RUN" && test ! -e "$RUN" && echo "deleted $RUN"
```

`screencapture -l` takes a Core Graphics window number; System Events' window `id` may not match it on every macOS version. If `-l` fails, the fallback captures the whole screen: then crop or check it for private content before keeping it.

## Status

**Container: verified** (2026-12-03): `scrot` in the runner saved the FEL search form at 1440x1024 with no host permission.

**Host: not verified.** Screen Recording was not granted on the test machine (2026-12-03), so `screencapture` failed and no picture was taken. The folder, report and cleanup rules were followed with text evidence only. Verify the commands above once the permission is granted, and record the result in the change log.
