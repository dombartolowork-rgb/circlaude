---
description: What clients still owe, and what was never billed - Xero receivables reconciled with the forecast, Teamwork billing tasks and email, read-only
---

Use the `circle-xero-receivables` skill. Client or job, if given: $ARGUMENTS

1. Open Xero in Orbit's browser and ask the user to sign in. While they do,
   run `circle forecast --due --json` and read the Teamwork billing tasks.
2. **Xero:** Aged Receivables Detail, aged by due date; failing that, Invoices >
   Awaiting payment (and Paid, last 6 months). If they can see neither, say so
   in one line and carry on.
3. **Reconcile** on job code: forecast billing due but no invoice, billing
   requests to Helen not actioned, amounts that disagree (ex VAT x 1.2), missing
   client POs. Budgets only for a disagreement; email only for invoices over 30
   days overdue.
4. Any source they cannot reach is skipped with one line saying so. Never stop
   for it.
5. Report in chat: sources, owed by client, the invoices, billing gaps, flags.
   Change nothing anywhere, and never contact a client about payment unless the
   user asks.
