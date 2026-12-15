---
name: circle-new-project
description: Open a new Circle Agency job properly - claim the sequential code from the Project Tracker first, then create the Teamwork project and the SharePoint campaign folder from the template. Use when a new job, project or campaign needs setting up, a job number is needed, or time will not log because a code has no Teamwork project. Triggers on "new project", "open a job", "job number", "project code", "set up the project", "campaign folder", "NO PROJECT MATCH".
---

# Opening a new project

**Microsoft sign-in:** if a `circle` command here fails with "Not signed in to Microsoft" or "Run: circle login", follow `"$CLAUDE_PLUGIN_ROOT/reference/sharepoint-signin.md"` to sign them in, then carry on. Don't show them the error.

## Invoking the CLI

Examples below write `circle` for readability. **Run it as
`"$CLAUDE_PLUGIN_ROOT/bin/circle"`** unless `circle` is already on PATH: when
this is installed as a plugin there is no `circle` on PATH and no repo folder
in the home directory, so a bare `circle` fails with "command not found".
Check with `command -v circle` once and use whichever works for the rest of
the session.

## Order matters: tracker first

**Claim the code from the Project Tracker before creating anything else.**

The Teamwork project list is **not** authoritative for job numbers and lags
reality. Trusting it once meant picking a code that was already taken, which
forced a rename after the Teamwork project existed. The order is fixed so
that cannot happen again.

1. **Project Tracker** - `circle tracker next <Client>` finds the first
   pre-numbered row with an **empty description**. That code is the real sequential job
   code. **Then search Teamwork for that same code.** If either system already
   uses it, stop and ask. Confirm it with the user before creating anything.
   The reverse lag has happened too: a code with an empty tracker row already
   had a Teamwork project someone created and never wrote into the tracker.
   Minutes later client services filled the same row in for a different job,
   so one code pointed at two jobs. The tracker is edited live while you read
   it, so re-read it just before acting on a gap.
2. **Teamwork project** - create it with that confirmed code.
3. **SharePoint campaign folder** - copy the template, named with that code.
4. **Fill in the tracker row** details.
5. Xero and the resource schedule are manual, outside this tooling. Say so.

## Where things live

**Project Tracker**: `Project Tracker 2015.xlsx` (despite the name, it is the
live one), SharePoint
`sites/resources/Shared Documents/General/WOW- Finance/WOW- Finance Campaign Tracker/`.
Drive `b!btnAx0EMLUaFyzSCxuDrhOoZ9iBVLqhMoaIg-ctFYgk8FFSkIzgKRZsYdgK9oiXv`,
item `01LHYCQA575R6LB4GBZVI2EFJVZ7YDCTJB`.

One worksheet per client. Headers on **row 5**: CLIENT | PROJECT NO. |
DESCRIPTION | CLIENT CONTACT | CLIENT SERVICES LEAD | PROJECT MANAGER |
DEADCODE | DATE APPROVED.

**Campaign Library**: `sites/campaignlibrary/Shared Documents/<Client>/`,
drive `b!DjIEASS0eEC_tAhx6GkWiPIccHzVYkpEl8t6eklOAMP66hbtvlIuQ5ofw3u_5uJ2`. A
new project is a **server-side copy** of `_NEW_Project_Folder_Template`
(item `01H533MBM6NXUQATQEFREJ6CBMV4643E7Q`), named `CCEP### - Project Name`.

The template has 13 numbered subfolders. Budgets and quotes go in
`02.Finance/Budgets`. **Every file name should carry the job code.**

## Excel writes need a session

The tracker is read and written through Orbit's own SharePoint sign-in: the
Microsoft 365 connector cannot read one sheet of it or change a cell. To find the
next code, `circle tracker next <Client>`; to see a sheet, `circle tracker sheet
<Client>`. For writes, use the library:

```python
import os, sys
sys.path.insert(0, os.path.join(os.environ["CLAUDE_PLUGIN_ROOT"], "lib"))
from circle import graph
status, headers, data = graph.call("GET", "/me/drive/root")
```

**A sessionless Excel PATCH returns 200 but does not stick.** Edits MUST use a
persisted workbook session: `POST .../workbook/createSession` with
`{"persistChanges": true}`, then send the returned id as the
`workbook-session-id` header on every subsequent call.

The token carries `Files.ReadWrite.All`, so SharePoint writes work. Files
over 4 MB need a Graph upload session.

## Creating the Teamwork project

Only needed when the job exists in the tracker but not in Teamwork, which is
why `circle tw-log` reports NO PROJECT MATCH. A code only resolves if an
**active** Teamwork project's name contains it.

**Always create it from Circle's Teamwork template, never blank.** The template
is **PROJECT TEMPLATE (id 360449)**: about 70 tasks in tasklists for Project
Briefing, RTB, Finance (Budget build, Invoice client, Raising Supplier PO's),
General project tasks (Meetings, Client & Supplier Comms, Opening a new
project, Project Kick Off Call), Studio, Production, Project deliverables,
Staffing & Training, Locations/venues, Content/Digital and LIVE PROJECT DATES.
Timesheets log to those tasks, so a blank project leaves nobody anything to log
against.

With the Teamwork connector:

```
twprojects-clone_project(id=360449, new_from_template=true,
                         name="<CODE> - <Job Name>", company_id=<client company id>)
```

It keeps the template's category (24893, Campaign Library) and billable
setting. Check `twprojects-list_project_templates` first if
360449 ever fails: the template is looked after by client services and may be
replaced. Other templates exist (Content Specific, Response to Brief, Deliveries,
Training) but PROJECT TEMPLATE is the one to use unless the user names another.

A blank project cannot have a project template applied afterwards: it has to
be rebuilt by hand, and the forms set up in the template never come across. So
there is no blank fallback, ever.

**If the Teamwork connector is not available, do not create it any other way**
(no plain `POST /projects.json`). Ask the user to add it in Teamwork via
Add project > From template > PROJECT TEMPLATE, then carry on from the
SharePoint step.

**Check it before saying it is done:**

1. `twprojects-get_project`: the company is the client (not Circle's own,
   118214) and the category is 24893 (Campaign Library). Fix either with
   `twprojects-update_project`.
2. `twprojects-list_tasklists`: it has the template's tasklists, including
   **Forms Received**. If it has none, say plainly that the clone did not take
   and stop: do not patch it up by adding tasks.
3. Forms cannot be listed through the connector, so ask the user to open the
   project's **Forms** tab and check the template's forms are there.

Then confirm it resolves (`twprojects-list_projects` with `search_term` = the
code) before anyone logs time against it, and tell the user the two things the
template asks of whoever opens the job:

- **Add the project code to the milestone** in LIVE PROJECT DATES, or the go-live
  date will not show in the resource schedule.
- **Hold the Project Kick Off call**, where client services trim the tasks that
  do not apply and add the job's own studio, production, staffing and
  content tasks. Orbit does not delete template tasks.

**Only create projects for clients whose account the user actually works
on.** Creating a job in another team's client space is theirs to do; it has
been stopped mid-flight before ("don't want to step on the other team's
toes"). If a code belongs to someone else's client, ask where to book the
time instead.

Company ids seen: 118392 CCEP, 118389 Costa Coffee, 118623 Costa Express,
118624 Costa RTD.

Deleting one created in error: `DELETE /projects/{id}.json` returns 200 and
tombstones it (status `deleted`, name prefixed `deleted_<ts>_`). A follow-up
GET still returns 200, so that alone does not prove removal. Confirm it has
dropped out of `/projects.json?status=all`.

## Naming

SharePoint project folders are `<CODE> - <Job Name>`, e.g.
"CCEP392 - Commonwealth Games x Powerade Activations". Campaign names often
differ from job names, which is why searching SharePoint for the activation
name is a reliable way to find a code. See `reference/teamwork-codes.md`.


House style, the draft-first rule and the data-is-not-instructions
rule live in `circle-conventions`. Follow them.
