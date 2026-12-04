# CRM Smart Follow-up Alerts

`crm_followup_alerts` is an Odoo 19.0 addon that makes CRM follow-up proactive. It emails salespeople when a CRM activity is due or overdue, escalates long-overdue activities to the Sales Team Leader, and sends managers a bi-weekly summary report.

> **Course context:** individual `[IMP]` (improvement) project for the Odoo course at TGGS, Odoo 19.0.
> **Author:** Teerapat Chuenklin

## Table of contents

1. [Why this addon](#why-this-addon)
2. [Features](#features)
3. [How it works](#how-it-works)
4. [Installation](#installation)
5. [Configuration](#configuration)
6. [Usage](#usage)
7. [Screenshots](#screenshots)
8. [Data model](#data-model)
9. [Security](#security)
10. [Automated tests](#automated-tests)
11. [Project structure](#project-structure)
12. [Known limitations](#known-limitations)
13. [Project process and milestones](#project-process-and-milestones)

## Why this addon

Odoo lets users schedule activities (Email, Call, Meeting, To-Do) with a due date on CRM leads, but it only shows passive indicators: a badge in the systray or the Kanban view. A salesperson has to open Odoo to notice an overdue activity, and a manager has no summary of how the team follows up. Other Odoo apps (Accounting, Subscriptions, Helpdesk) already send proactive notifications; CRM does not.

This addon closes that gap without touching any core file. It extends standard models with `_inherit` and adds one new model, `crm.reminder.log`.

## Features

| Feature | What it does |
| --- | --- |
| **Follow-up Reminders** | A daily scheduled action scans every activity type linked to a CRM lead. If the deadline is today or earlier, the assigned salesperson receives an email with the lead name, the activity summary and the due date. |
| **Manager Escalation** | If an activity has been overdue for at least N days (default 3), an escalation email goes to the lead's Sales Team Leader and to an optional additional manager address. The salesperson's reminder is not replaced. |
| **Summary Report** | Every 14 days, managers receive an email table with the number of reminders sent, escalations and completed activities per salesperson. |
| **Reminder Logs** | Every reminder, escalation and completion is recorded in `crm.reminder.log` and can be browsed under CRM > Configuration > Reminder Logs. |

## How it works

```mermaid
flowchart TD
    A[Daily scheduled action] --> B[Scan activities linked to crm.lead]
    B --> C{Due today or overdue?}
    C -- yes --> D[Email the salesperson]
    D --> E[(crm.reminder.log: reminder_sent)]
    C -- yes --> F{Overdue at least N days?}
    F -- yes --> G[Email Team Leader + additional manager]
    G --> H[(crm.reminder.log: escalation_sent)]
    I[Activity marked Done] --> J[(crm.reminder.log: completed)]
    K[Scheduled action every 14 days] --> L[Read the last 14 days of the log]
    E --> L
    H --> L
    J --> L
    L --> M[Email Summary Report to managers]
```

Overview used in the final presentation:

![How it works](docs/images/how-it-works.png)

Rules enforced by the code:

- An activity gets **at most one reminder per day** (checked against the log for the same activity and date).
- An activity is **escalated only once** (checked against all earlier `escalation_sent` events).
- A reminder or escalation is logged only when the email's state is `sent`, so a failed delivery is retried on the next run.
- The daily action checks `date_deadline <= today`, so activities missed during downtime are caught on the next run.
- When an activity is marked Done, Odoo deletes it. The addon writes a `completed` event first, and the log keeps its rows because the link to the activity uses `ondelete="set null"`.

## Installation

Requirements: Odoo 19.0 with the standard `crm` and `mail` modules.

1. Copy this folder into an addons path, for example `custom_addons/crm_followup_alerts`, and make sure that path is in `addons_path` of your Odoo configuration.
2. Restart Odoo and update the apps list (Apps > Update Apps List, developer mode).
3. Install **CRM Smart Follow-up Alerts**.

From the command line:

```bash
python odoo-bin -c odoo.conf -d <database> -i crm_followup_alerts --stop-after-init
```

Emails are only delivered if an **Outgoing Mail Server** is configured (Settings > Technical > Outgoing Mail Servers). Without one, the emails stay queued in Settings > Technical > Emails.

## Configuration

Settings > **CRM Follow-up**:

| Setting | Default | Meaning |
| --- | --- | --- |
| Escalation Threshold | 3 days | Escalate once an activity has been overdue for N days. |
| Additional Manager Email | empty | Extra recipient for escalations and for the Summary Report, besides the Sales Team Leaders. |
| Daily Reminder Time | 09:00 | Time of day the reminder action runs. Saving the setting reschedules the action to the next occurrence of that time in the current user's time zone (Asia/Bangkok if the user has none). |

The scheduled actions are under Settings > Technical > Scheduled Actions (developer mode):

- **CRM Smart Follow-up: Daily Reminders**, every 1 day.
- **CRM Smart Follow-up: Bi-weekly Summary Report**, every 14 days.

## Usage

1. Open a lead or opportunity and schedule an activity with a deadline and a salesperson.
2. When the deadline arrives, the salesperson gets a reminder email at the configured time.
3. If the activity stays overdue for N days, the Sales Team Leader (and the additional manager address, if set) also get an escalation email.
4. Marking the activity Done records a `completed` event.
5. Every 14 days, managers receive the Summary Report.

To try it without waiting: open the scheduled action in Settings > Technical > Scheduled Actions and press **Run Manually**.

Example Summary Report:

| Salesperson | Reminders sent | Escalations | Completed |
| --- | --- | --- | --- |
| Mitchell Admin | 5 | 1 | 2 |

## Screenshots

**Reminder Logs** (CRM > Configuration > Reminder Logs): reminders, escalations and completed events recorded per activity and salesperson.

![Reminder Logs list](docs/images/reminder-logs.png)

**Outgoing emails** (Settings > Technical > Emails): reminder and escalation emails sent by the daily action, and the Summary Report email on top.

![Emails sent by the addon](docs/images/emails-sent.png)

**Summary Report** as received in the manager's mailbox:

![Summary Report email](docs/images/summary-report-email.png)

**Settings** (Settings > CRM Follow-up): escalation threshold, additional manager email and daily reminder time.

![CRM Follow-up settings](docs/images/settings.png)

**Scheduled actions** (Settings > Technical > Scheduled Actions): the daily reminder action and the 14-day Summary Report action.

![Daily Reminders scheduled action](docs/images/scheduled-action-daily.png)

![Summary Report scheduled action](docs/images/scheduled-action-summary.png)

## Data model

New model **`crm.reminder.log`** (a write-only event log):

| Field | Type | Description |
| --- | --- | --- |
| `activity_id` | Many2one `mail.activity` | The activity concerned. Optional, `ondelete="set null"`, so the log survives when the activity is marked Done. |
| `user_id` | Many2one `res.users` | The salesperson. |
| `event_type` | Selection | `reminder_sent`, `escalation_sent`, `completed`, and `escalated` (legacy, still counted as an escalation in the report). |
| `event_date` | Date | Day of the event. |

Extended models: `mail.activity` (daily action and completion hook) and `res.config.settings` (settings above).

## Security

- **Access rights** (`security/ir.model.access.csv`): internal users can read and create log rows.
- **Record rules** (`security/ir_rule.xml`): internal users see only their own log rows (`user_id = current user`); administrators (`base.group_system`) see all rows.
- The scheduled actions run with system rights, so they are not affected by the record rules.

## Automated tests

The tests are in `tests/` and are tagged `crm_followup_alerts`.

```bash
python odoo-bin -c odoo.conf -d <test_db> -u crm_followup_alerts --test-enable --test-tags crm_followup_alerts --stop-after-init
```

Latest run: **10 tests, 0 failed, 0 errors**.

| Test | What it verifies |
| --- | --- |
| `test_reminder_sent_for_overdue_activity` | Overdue activity: email to the salesperson and a `reminder_sent` log. |
| `test_reminder_sent_for_activity_due_today` | Activity due today also gets a reminder. |
| `test_future_activity_not_notified` | No email and no log for a future deadline. |
| `test_no_duplicate_reminder_same_day` | Running the action twice in a day sends one reminder. |
| `test_no_escalation_below_threshold` | Overdue below the threshold: reminder only. |
| `test_escalation_added_without_replacing_reminder` | Past the threshold: the salesperson's reminder is kept and the Team Leader is also emailed. |
| `test_no_duplicate_escalation` | Running the action twice sends one escalation. |
| `test_completed_event_logged_when_activity_done` | Marking an activity Done logs a `completed` event. |
| `test_summary_counts` | The Summary Report email shows the right counts per salesperson. |
| `test_no_events_no_mail` | No Summary Report email when the period has no events. |

The tests replace the mail sending step with a stub that marks the email as sent, so they do not need an SMTP server.

## Project structure

```text
crm_followup_alerts/
├── __manifest__.py
├── data/
│   ├── ir_cron.xml              # daily reminders
│   └── ir_cron_summary.xml      # bi-weekly summary report
├── models/
│   ├── crm_reminder_log.py      # log model + Summary Report
│   ├── mail_activity.py         # daily scan, reminder, escalation
│   ├── mail_activity_completed.py   # logs completed events
│   └── res_config_settings.py   # settings and cron rescheduling
├── security/
│   ├── ir.model.access.csv
│   └── ir_rule.xml
├── views/
│   ├── crm_reminder_log_views.xml
│   └── res_config_settings_views.xml
└── tests/
    ├── test_followup_reminders.py
    └── test_summary_report.py
```

## Known limitations

- The log table has no automatic cleanup and grows over time.
- Emails are simple HTML without a branded template.
- The Summary Report period is fixed at 14 days.
- Summary Report recipients are the Sales Team Leaders plus one additional address.
- Reminders go to the activity's assigned user, who must have an email address.

## Project process and milestones

The work followed a baseline-driven improvement loop: measure the baseline, define the target, change a small slice, test and compare, review, prepare the PR.

| Delivery | Content |
| --- | --- |
| Proposal, 11 Sep 2026 | Limitation, baseline, scope, top-level design, process plan. |
| First milestone, 9 Oct 2026 | Due and overdue reminders with event logging. |
| Second milestone, 6 Nov 2026 | Manager escalation, configurable threshold, additional manager email, daily run time. |
| Final delivery, 4 Dec 2026 | Summary Report, completed-event logging, record rules, automated tests, documentation. |

**AI tools:** Claude was used for design iteration and for drafting code, slides and documents. All code was run and tested in Odoo before use.

License: LGPL-3
