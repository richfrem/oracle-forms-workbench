# How Java components work in Oracle Forms

A Forms form runs in two places: the **Forms runtime on the server** (`frmweb`, runs the PL/SQL) and the
**Java client** (FSAL or an applet, draws the screen; its classes are in `frmall.jar`). A Java component
is a class the **client** loads and draws in a **Bean Area** item. PL/SQL on the server talks to it
through the Forms protocol; there is no direct call between them.

| Direction | PL/SQL side | Java side |
|---|---|---|
| Forms to Java | `SET_CUSTOM_PROPERTY(item, rec, 'NAME', 'value')` | `setProperty(ID id, Object value)` with `ID.registerProperty("NAME")` |
| Java to Forms (read) | `GET_CUSTOM_PROPERTY(item, rec, 'NAME')` | `getProperty(ID id)` returns the value |
| Java to Forms (event) | `WHEN-CUSTOM-ITEM-EVENT`: `:SYSTEM.CUSTOM_ITEM_EVENT`, parameters via `GET_PARAMETER_LIST(:SYSTEM.CUSTOM_ITEM_EVENT_PARAMETERS)` + `GET_PARAMETER_ATTR` | `CustomEvent ce = new CustomEvent(handler, ID)`; `ce.setProperty(ID, value)`; `dispatchCustomEvent(ce)` |

## The class

- Extends `oracle.forms.ui.VBean` (in `frmall.jar`; itself an `oracle.ewt.lwAWT.LWContainer`, an AWT
  container). Override `init(IHandler)`, `setProperty`, `getProperty`, `paint(Graphics)`.
- Keep the handler from `init`; it is the source of every `CustomEvent`.
- Register listeners in `init`, not the constructor (javac `this-escape` warning otherwise).
- Return `true` from `setProperty` for your properties; pass the rest to `super`.
- Names are matched case-sensitively as registered; PL/SQL passes them in upper case by convention.

## Two kinds Oracle names

- **Pluggable Java Component (PJC)**: a class that *replaces* a standard item's look (Implementation
  Class on a text item, button, check box). Extends the matching `oracle.forms.ui.V*` class.
- **Java bean on a Bean Area**: a new control. This skill builds these (`VBean`). The `FBean` PL/SQL
  package can drive any plain JavaBean without a `VBean` wrapper; not used or verified here.

## Why a painter class

The skill's kinds split drawing into `<Class>Painter` (plain `java.awt`, no Forms classes). It can be
drawn headless to a PNG and unit-tested without a Forms session; the bean is a thin adapter. This is what
made the FEL process bar right on its first run in FSAL.

## Facts checked on this testbed (2026-12-03)

- `frmall.jar` 14.1.2 is Java 17 bytecode (manifest `Created-By: 17.0.12`) and signed by Oracle.
- `javac --release 17` from JDK 25 compiles against it; `--release 11` would fail (class version 61).
- FSAL (frmsal.jar 14.1.2 on Java 25) downloaded and ran an **unsigned** component jar listed in
  `archive`; it caches jars per server in the user's temp folder (`.../frmsal/<host>/14.1.2.0/`).
