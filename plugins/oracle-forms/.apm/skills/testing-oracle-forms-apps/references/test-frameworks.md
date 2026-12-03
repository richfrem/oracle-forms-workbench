# Test frameworks and tools for Oracle Forms

What else exists for testing a running Forms app, and what was verified here. Checked 2026-12-03 on macOS with Forms 14c in FSAL.

## Contents

- [Summary](#summary)
- [The method used here](#the-method-used-here)
- [Robot Framework](#robot-framework)
- [SikuliX and image matching](#sikulix-and-image-matching)
- [Java Access Bridge (Windows)](#java-access-bridge-windows)
- [Oracle Application Testing Suite](#oracle-application-testing-suite)
- [Selenium and browser tools](#selenium-and-browser-tools)
- [Choosing](#choosing)

## Summary

| Tool | What it drives | Status here |
|---|---|---|
| Accessibility + `java.awt.Robot` + trace + SQL (`scripts/`) | Any FSAL form on macOS | **Verified**: 5 FEL scenarios, 38 checks |
| Robot Framework | Keyword tests; calls Python or other libraries | Host suite verified (2/2); container dry run and headless smoke verified ([container-runner.md](container-runner.md)) |
| SwingLibrary / RemoteSwingLibrary | Swing components inside the JVM | Not verified. Forms draws its own components; may not see Forms items |
| SikuliX | Image matching on screen pixels | Loads in the container runner (Xvfb, no host permission); anchor matching not run yet |
| Java Access Bridge | Java accessibility on Windows | Not verified |
| Oracle Application Testing Suite (OATS) | Forms-aware record and replay | Not verified; commercial; check current support status with Oracle |
| Selenium | HTML in a browser | Does not apply: Forms is a Java client, not HTML |

## The method used here

Find with the macOS accessibility tree, act with `java.awt.Robot`, see with a test-mode trace, prove with SQL ([driving-and-testing-fsal.md](driving-and-testing-fsal.md)), organised as scenarios ([scenarios.md](scenarios.md)). It needs no extra install beyond a JDK and no screen capture. Limits: macOS only as written, field values are not readable from the screen, and menus are driven by position and keys.

## Robot Framework

A keyword-driven test framework in Python. Tests read as tables of keywords, with reports and logs built in. For Forms the useful shape would be keywords that call this skill's scripts (`Click Button  New request`, `Trace Should Contain  Draft saved`, `Query Should Return  ...`). Built as `scripts/FsalHostLibrary.py` with a starter suite in `assets/robot-host/`; the container runner uses SikuliX and DatabaseLibrary instead. The host suite passed on live forms; the container runner is built and its smoke test passed.

## SikuliX and image matching

Finds elements by matching screenshots of them, then clicks. It works on any drawn UI, including Forms, but breaks when fonts, colours, theme or window size change, and on macOS it needs Screen Recording permission. Use it only where the accessibility tree has nothing (for example a picture-only button). Not verified.

## Java Access Bridge (Windows)

On Windows, Java accessibility is exposed to other programs through the Java Access Bridge (enabled with `jabswitch -enable` or in the JRE's `accessibility.properties`). Tools that use it can list Forms items much as System Events does on macOS. `java.awt.Robot` works on Windows without special permission. The trace and SQL parts of the method carry over unchanged. Not verified.

## Oracle Application Testing Suite

Oracle's own functional and load testing product had Forms-specific recording (it understood Forms items rather than pixels). It is a separate, licensed product; check its current support status before planning on it. Not verified.

## Selenium and browser tools

Do not apply. Even when Forms is started from a browser page, the form itself is a Java client that draws its own components; there is no HTML document to query.

## Choosing

1. Start with the method in this skill: scenarios with trace and SQL checks.
2. Want reports and a keyword table for testers: wrap the same steps in Robot Framework.
3. A screen element the accessibility tree cannot see: image matching for that element only.
4. Windows: Java Access Bridge for finding; Robot, trace and SQL as here.
