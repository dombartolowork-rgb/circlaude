---
name: circle-xero-receivables
description: Find which client invoices are still unpaid in Xero, read-only, from whatever the user's own Xero login can see - who owes what, on which job, how overdue - then reconcile it against the Revenue Forecast, the Teamwork billing tasks, job budgets and email, to catch work that was never invoiced, billing requests finance has not actioned, missing client POs and invoices already paid. Use when someone asks what clients owe, which invoices are unpaid or overdue, whether a client has paid, what has not been billed yet, or for debtors or aged receivables. Triggers on "outstanding payments", "who owes us", "unpaid invoices", "overdue invoices", "has X paid", "what does Subway owe", "debtors", "aged receivables", "awaiting payment", "money owed", "what haven't we billed", "unbilled", "has this been invoiced".
---

# What clients still owe, and what was never billed

**Read only, everywhere.** Nothing in Xero, Teamwork, SharePoint or Outlook is
created, edited, sent or completed by this skill. Orbit's browser refuses clicks
on Save, Submit, Approve, Send, Email and Delete on xero.com, and that stays the
case here.

**Never connect or suggest the claude.ai Xero connector.** It is not approved at
Circle. Xero goes through the website, in Orbit's own browser.

**Every source is optional. Never stop because one is missing.** People's access
differs: some see every sales invoice in Xero, some none; only the SLT can open
the Revenue Forecast. Run what the user can reach, and in the report say in one
line each which sources were used and which were skipped and why. A skipped
source is not an error and needs no apology or troubleshooting.

Two parts: **A** reads what is owed in Xero. **B** reconciles it with everything
else. For "has X paid" on one invoice, A alone is enough; offer B in one line.
For "who owes us" or "what haven't we billed", do both.

---

# A. Xero: what is unpaid

## A1. Open Xero and let them sign in

```bash
circle browser-open https://login.xero.com/
```

Tell them straight away: "A browser window has opened on the Xero sign-in. Sign
in there (and do the code on your phone), then tell me." Never type a password or
a code for them. **Start part B's forecast and Teamwork reads while they sign
in**: they need no browser.

If they have more than one Xero organisation, check the org name at the top left
is **Circle** before reading anything.

Driving the page (all with `--tab xero`): `circle browser-eval "<js>"` to read,
`circle browser-click "<text>"` to open a menu or tab, `circle browser-shot
<file.png>` to look (save it in the scratchpad, never in a shared folder). To go
to an address, `circle browser-eval "location.href='<url>'"`. URLs contain the
org short code, `!fhqDw` for Circle: if theirs differs after sign-in, use theirs.

If they would rather not sign in to Xero, skip to B and say the result covers
billing, not payment.

## A2. First choice: the Aged Receivables report

Reporting > **All reports**, search "Aged Receivables", open **Aged Receivables
Detail** (Summary if Detail is not offered).

- **Ageing by: due date**, so the buckets mean "how overdue".
- Date: today. Click **Update**, then read it with
  `circle browser-eval "document.body.innerText" --tab xero`. Check the last
  client and the grand total both appear in what you read before using it.

For each invoice: **contact (client), invoice number, reference, invoice date,
due date, amount due**, and its bucket.

Do **not** use Export > Excel unless the page cannot be read: it puts client
financials in Downloads. If you must, read it with stdlib `zipfile` and delete it
afterwards, telling the user.

## A3. Fallback: the invoice list

No Aged Receivables in their Reporting? Business > **Invoices**, the **Awaiting
payment** tab (and **Overdue** if it is its own tab). Read every page, counting
rows. Use the **Due** column (after part-payments), never the invoice total.

Leave out drafts and invoices awaiting approval: nothing is owed on them yet.
Mention their count in one line, since they may be bills someone forgot to
approve.

**Also read the Paid tab for the last 6 months** if B will run: B needs to know
what *has* been invoiced, not only what is unpaid. Note number, reference,
contact, date and total.

**An empty list is not "nothing owed".** Many Circle roles only show invoices
the user raised themselves, so Awaiting payment (0) and Draft (0) usually mean
"none of yours". If Reporting offers only the Projects reports (A4), treat the
invoice list as out of reach and say so.

## A4. They can see neither: the Project Summary report

Most roles below finance get only the four **Projects** reports (Dom's does). Say
in one line that payment status is not visible to them, then read **Project
Summary**, which shows what has been **invoiced per job** even without access to
sales invoices. That still answers "what was never billed", just not "who has
paid". Helen Chapman (finance) has the aged debtors list for payment status.
Never guess paid status from anything else.

`https://reporting.xero.com/!fhqDw/v1/Run/4004`:

1. Project Status: `circle browser-click "" --css 'input[role=combobox]' --tab xero`,
   then `circle browser-click "Select all" --tab xero` (the options are a listbox
   that only shows in `document.body.innerText` once the box is focused).
2. Date range: leave "This financial year" (calendar year at Circle).
3. **Update**, wait about 10 seconds, then read the table cell by cell, never from
   `innerText` (empty cells collapse and shift columns):
   `circle browser-eval "JSON.stringify(Array.from(document.querySelectorAll('table tr')).map(r=>Array.from(r.querySelectorAll('th,td')).map(c=>c.innerText.trim())))" --tab xero`
4. 100 rows a page ("Showing items 1-100 of 283"). `circle browser-click ""
   --css 'button[aria-label*="ext"]' --tab xero` for Next page, read again, until
   the last page.

Rows are grouped under the client contact with `Total ...` lines; a project row
has 13 cells: name, status, created, closed, estimate, estimated cost, estimated
charge, cost, charge, **Invoiced Amount**, uninvoiced, profit, profit %. The name
starts with the job code (`CCEP419 - Carrefour Cup Videos`).

- **Invoiced Amount is ex VAT and only counts invoices dated in the date range.**
  A job invoiced partly in December last year shows only this year's part.
- **Charge and Uninvoiced** are pass-through costs on the project, not client
  billing: ignore them for this.

---

# B. Reconcile

Join everything on the **job code** (`SUB133`, `CCEP419`). Xero project names
start with it; invoice references usually carry it. **Codes do not always agree
between systems**: the same job can have one prefix in the forecast and another in Xero, and
the forecast adds suffixes (`SUB096E` for Xero's `SUB096`). A forecast code with
no Xero match is first checked by client, name and amount before it is called
"never billed".

**Amounts: Xero is inc VAT. The forecast and budgets are ex VAT.** Multiply ex VAT
by 1.2 before comparing, show the working, and treat overseas clients (Subway
International B.V., Coca-Cola NL) as a question, not a mismatch: they may be
zero-rated.

## B1. Revenue Forecast (SLT only)

```bash
circle forecast --due --json
```

The **first line is always a status**. Act on it, then carry on regardless:

| First line | Do |
|---|---|
| `FORECAST: ok - <files>` | use the JSON below it |
| `FORECAST: not-signed-in` | the user has not done Orbit's SharePoint sign-in. Offer it once (`reference/sharepoint-signin.md`); if they would rather not, skip |
| `FORECAST: no-access` | not on the Forecasting site. Skip, one line in the report, never suggest they ask for access |
| `FORECAST: not-found` / `unreadable` | skip, and mention it so Dom can look at the file |

`--due` keeps only billing months up to this one: the work the forecast expected
to be invoiced by now. Each row has `fy`, `likelihood` (1 = PO given, 0.75 =
unsigned, 0.25 = pipeline), `client`, `code`, `campaign`, `director`, `budget`,
`billing` (`{"2026-09": 50000}`), `notes`.

- **One job can have several rows** (stages, pass-through, extras). Sum by code.
- **Notes explain a lot**: "Billed Dec'25", "part invoiced last year, balance
  to PO". Read them before calling anything a gap.
- Use the current and next year's files only (the default). Next year's file can
  hold jobs billed early ("Billed Dec'26 for 2027").
- The forecast is a plan, kept by hand. A gap against it is a **question for the
  Project Director**, never proof that billing was missed.
- **Roadshow and conference programmes are allocated across lines and years**
  (notes like "Allocation per event" or "taken into last year"), so forecast and
  invoiced totals can differ by six figures with nothing wrong. List
  these separately as "programme allocations to check with finance", never among
  the gaps.

**No forecast access?** The job list for B2 comes from Teamwork projects instead,
and the "expected by now" check is replaced by the billing task's own state. Say
the result is narrower.

## B2. Teamwork billing tasks

`twprojects-list_tasks`, `search_term: "Invoice"`, `show_completed: true`,
`page_size: 200`, created in the last 12 months, fields `id, name, description,
status, completedAt, createdAt, assignees, tags, tasklist`. Repeat with
`search_term: "Billing"` (some are named "Client Billing"). Keep tasks in a
**Finance** tasklist, or tagged Client Billing (tag 87733). Map each `projectId`
to its project (`twprojects-get_project`), whose name starts with the job code.

Read each task's state. **The template puts a blank "Invoice client" task on every
new project, assigned to the client services teams**, so an open task is not by
itself a billing request:

| Task looks like | Means |
|---|---|
| assigned to Helen Chapman (358867), or has a description, and **completed** | finance actioned it: an invoice should exist |
| the same, **not completed** | **billing asked for, not yet actioned**. Say how many days since it was created |
| blank, assigned to teams only, not completed | billing not asked for yet |
| several on one job ("75% upfront", "final 25%", "for SUB125-B") | staged billing: check each stage |

**The Client Billing tag is not a signal**: the template sometimes adds it to the
blank task too. **And tasks lag**: finance often invoices without ticking the task
off (a request can sit open for weeks after the invoice is in Xero). When
Xero shows the invoice, Xero wins: report it as "invoiced, task not closed", not
as a request waiting on finance. Ignore other finance tasks the search picks up
("Supplier invoice received", "New Supplier Request Form", "Pull Xero finance
report").

From the descriptions, take the **amount** and the **client PO number** (CCEP POs
look like `88003xxxxx`; "PO: N/a" means none).

## B3. The cross-checks

Report only what turns up. Each finding names the job, the figures and where
each came from.

1. **Due to bill, no invoice.** In the forecast with a billing month that has
   passed (or a completed billing task), and no Xero invoice for that code in
   the last 12 months. Ask the Project Director (forecast) or the project owner
   (Teamwork).
2. **Asked for, not actioned.** A real billing request still open after 5 working
   days. List it for a nudge to Helen.
3. **Actioned, not in Xero.** Task completed but no invoice the user can see. If
   their Xero view is partial, say it may simply be out of their view.
4. **Amount mismatch.** Invoiced (inc VAT) differs from the forecast or budget × 1.2
   or the task amount by more than £1. Staged billing first: add the stages up.
5. **PO missing.** A client that uses POs (CCEP always; any task giving a PO)
   whose Xero invoice reference does not carry it. Clients often refuse to pay
   these, so put it first among the **overdue** invoices it applies to.
6. **Forecast at 75% but already invoiced.** The forecast says no PO yet: likely
   the invoice will stall, or the forecast is stale. Either way it is worth
   saying.

## B4. Budgets, only for a disagreement

Do not open budgets for every job. Only when check 4 (or a missing amount) needs
it: the job's `02.Finance/Budgets` folder on the Campaign Library
(`sharepoint_folder_search` for the job folder, then the newest budget, or a
`Final Reconciled` subfolder if there is one, which wins). Read the total from
the PREVIEW sheet. `read_resource` can drop rows from an xlsx: if the total is
missing or odd, say "budget unreadable" rather than trust it.

## B5. Email, only for overdue invoices

For each invoice **over 30 days overdue** (cap at 10, oldest first),
`outlook_email_search` on the invoice number, then on the job code with
"invoice", "remittance", "payment" or "PO". Look for:

- **remittance or "paid on"**: probably paid, Xero not yet reconciled. Say so, and
  that it should not be chased;
- **a query or rejection** ("needs a PO", "wrong entity", "please reissue"): the
  real reason it is unpaid;
- the user's own earlier chase, with its date.

Their mailbox only shows what they were copied on: silence means nothing.

---

# Report it

In chat, nothing written to a file unless they ask.

1. **Sources**, one line each: Xero (which view, date), Forecast (file and saved
   date, or "skipped: no access"), Teamwork (tasks read), budgets and email if
   used.
2. **Owed** (from A): totals by client, largest first, with how much is overdue,
   then grand totals. All inc VAT.
3. **Invoices** by client, oldest due first: number, job code, due date, **days
   overdue** (or "not yet due"), amount due, and any B5 finding beside it.
4. **Billing gaps** (from B3), grouped: never invoiced, asked for and not
   actioned, amounts that disagree, missing POs. Each with who to ask.
5. **Flags**: anything over 60 days, part-paid, credit notes (netted, shown
   separately), non-GBP (own currency, kept out of GBP totals), references that
   are not job codes.

**One client or one job asked about?** Filter to it, but say in one line if the
same client has other overdue invoices or billing gaps.

# Next steps, only if they ask

- **Chasing a client for payment is finance's job.** Never draft to a client about
  money unless the user explicitly asks, and then only as a draft shown in chat.
- Offer instead: one internal note to Helen (requests not actioned, invoices
  missing a PO) or to the Project Director (forecast gaps), draft first.
- Never complete, reassign or comment on a Teamwork task, and never edit the
  forecast, from this skill.

# Handle it as confidential

This is client financial data, and the forecast is SLT-only. Keep it in chat.
Never paste forecast figures into anything a non-SLT colleague will read, never
into Teams, WhatsApp or a shared file, and never to a client.
`circle forecast` deletes its download as soon as it has read it; do the same with
anything else you download.

# Clean up

```bash
circle browser-close
```

Their Xero sign-in stays in Orbit's browser for next time. On a shared or
borrowed laptop, `circle browser-close --wipe`.
