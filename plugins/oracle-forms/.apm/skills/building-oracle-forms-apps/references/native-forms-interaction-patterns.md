# Native Forms interaction patterns

Each pattern: when to use it, how to build it natively, and when it adds needless complexity. Pixel values are starting points that must be confirmed in the runtime ([visual-design-system.md](visual-design-system.md)).

## Contents

- [Dashboards and queues](#dashboards-and-queues)
- [Workspaces](#workspaces)
- [Dialogs and pickers](#dialogs-and-pickers)
- [Scheduling](#scheduling)
- [Actions and status](#actions-and-status)
- [Data display and system states](#data-display-and-system-states)
- [Messages](#messages)

## Dashboards and queues

- **Role-specific dashboard.** Use when a role starts the day with the same questions (what is waiting, what is late). Native: a content canvas with a few display items driven by one API call; metric cards only if a catalogue component exists. Too much: more than about six figures, or figures nobody acts on.
- **Searchable work queue.** Use when the person works through a list. Native: a read-only multi-record block, a search item that requeries through an API, a default filter for the person's own work. Too much: a queue of ten rows needs no search.

## Workspaces

- **Master-detail workspace.** Use when the detail only makes sense in the master's context (case and its parties, documents, history). Native: master block plus a tabbed or stacked detail area, selection drives detail. Avoid when the detail is edited on its own often; give it its own form.
- **Tabbed canvas.** Use for peer views of one record, at most five tabs. **Stacked canvas** for a part that appears on demand. Avoid hiding required data behind a tab the person might not open.

## Dialogs and pickers

- **Modal data-entry dialog.** Use for a short, self-contained input (reason, outcome). Native: a modal window and canvas, Save and Cancel, focus on the first field. Avoid for long forms; make those a workspace.
- **Searchable list of values.** Use whenever a person picks a reference record (party, courtroom, code). Show names, not IDs; return the ID silently. Avoid a LOV for fewer than about five values; use a poplist.
- **Modal date and appointment selection.** Use when availability matters (free slots, conflicts). Native: a modal list of open slots from an API, with the person's choice confirmed. Avoid a free-typed date when only some dates are valid.

## Scheduling

- **Full-screen resource scheduling.** Use only for real resource planning (courtrooms, staff, rooms). Native first: a list grouped by resource and day. A calendar component is justified when people must see overlap and gaps at a glance; it needs a native fallback list.

## Actions and status

- **Context-sensitive actions.** Show only actions the record's state and the person's role allow, and let the server say which (an allowed-actions call), not the form. Disabled actions need a reason on hover or in the status line. Never show internal action codes.
- **Workflow status indicator.** Use for records with a lifecycle. Native first: a status display item and a poplist. A process-bar component is justified for long, branching lifecycles, with unknown and waiting states shown as such.
- **Activity timeline.** Use when "what happened" matters (case history). Native: a read-only grid in time order with local time zone. Component only if grouping or icons change decisions.

## Data display and system states

- **Read-only data grid.** Left-align text, right-align numbers, one date format, columns wide enough for their heading, sensible row height, no raw IDs. 
- **Empty, loading, denied and conflict states.** Every list has a plain-language empty message and every action has a denied and a conflict message. Empty: say what would fill it. Denied: say the person lacks the permission, not the mechanism. Conflict: say someone else changed the record and offer to reload. Loading: only if a call takes longer than about a second.

## Messages

- **Confirmation.** Ask only for actions that are hard to undo or leave unsaved work (Save, Discard, Cancel). Never confirm routine saves.
- **Validation.** Say what to fix, next to the field when possible, in the person's words. Database rule codes are for logs.
