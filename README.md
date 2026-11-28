# Meridian Receivables

Private working notes for the Handle Forward Deployed Engineer take-home. Meridian Insurance Brokers is a fictional Brazilian broker. The exercise takes place on Monday, November 9, 2026.

## Problem we're investigating

Alex Moraes runs receivables. The team compiles insurer portal and email reports into a weekly workbook, then follows up with clients about open installments. The Atlântica email thread shows how quickly the workbook and the conversation can diverge. A receipt can be waiting for insurer confirmation, an extension can be approved for a date the client cannot meet, and a dispute can refer to several plausible installments.

Our working question is whether Júlia can turn the latest workbook and client correspondence into an accurate, prioritized follow-up without reconstructing every case by hand. Alex's video and answers will determine which part is worth building.

## What we have reviewed

| Material | Status |
| --- | --- |
| November 2 and November 9 receivables workbooks | Profiled and compared locally |
| Atlântica client email thread | Reviewed against both snapshots |
| Alex's video | Pending |
| Chat with Alex | Interview questions prepared. Customer answers pending |

Challenge materials and customer correspondence are kept outside this repository.

### Workbook comparison

| Snapshot | Installment rows | Open | Paid | Cancelled |
| --- | ---: | ---: | ---: | ---: |
| Nov 2 | 1,452 | 1,413 | 27 | 12 |
| Nov 9 | 1,467 | 1,369 | 80 | 18 |

The comparison uses insurer, policy number, endorsement, and installment as a candidate identity. Preserve letter prefixes and leading zeros in policy numbers. There are 1,342 keys with one row in each snapshot, including 53 changes from open to paid, 6 from open to cancelled, and 43 current due date changes. There are 112 keys only in the new snapshot and 91 only in the prior snapshot. Treat a missing row as absent from the report until its disposition is verified.

Ten keys present in both snapshots have more than one row on at least one side. Keep those rows visible for review and preserve their workbook row numbers. Normalize localized BRL amounts, day-first dates, and group-name variants. Flag broken current due dates, preserve installment zero, and resolve columns by header because the second workbook adds a `Days Overdue` column. Workbook order can change from week to week.

### Atlântica cases

- **Fleet installment 5.** The insurer approved an extension to November 15. The client requested November 30 and says funds release November 25. The November 9 workbook still shows the installment as open and records another request to the insurer on November 5. Keep the approved date, requested date, and pending follow-up visible. Confirm with Alex how the cancellation notice should affect priority.
- **Property installment 4.** The email reports a payment and an attached receipt. A strong workbook match was still open on November 2 and changed to paid after insurer confirmation on November 4. Retain the distinction between a client-reported payment, receipt received, and insurer confirmation.
- **Cargo amount dispute.** The client corrected the entity to Atlântica Portos, and there are two plausible installment rows with purchase-order dispute notes. One records that the insurer supplied a breakdown on November 6 and confirmed the amount. The email gives no policy number, so the exact installment still needs confirmation.

## What we learned from Handle

- Handle combines a System of Record for insurance records with agents for quoting, payment validation, collections, reconciliation, and claims. The walkthrough shows an agent surfacing a vehicle trim exception for broker review while other quote results are already available. [Handle walkthrough](https://www.youtube.com/watch?v=4522ml1Tc6A)
- Organization settings manage insurer credentials and system connections. Agent settings expose controls such as schedules, collections eligibility rules, and channel instructions. Handle documents saving a policy-number mapping rule per insurer portal for payments in SICAS. [September product update](https://usehandle.ai/es/novedades/product-update-2026-09-15)
- Handle publicly describes AWS, managed PostgreSQL, and a BigQuery data lake. The earlier architecture exercise proposed queues, workers, and structured configuration with free-text instructions as ways to reproduce the visible behavior. Handle's configuration storage format, including whether it uses Markdown, and its execution architecture remain unverified. [Security documentation](https://usehandle.ai/es/seguridad) · [September product update](https://usehandle.ai/es/novedades/product-update-2026-09-15)
- Handle's Pimsa case reports a 9.6-minute median to comparison, a quote on 94.5% of requests, and a quote on 66% of portal attempts. In RSKM, 26 of 129 contacted installments were paid after outreach, 23 before the due date. The RSKM study had no comparison group. [Pimsa](https://usehandle.ai/es/casos-de-exito/pimsa) · [RSKM](https://usehandle.ai/es/casos-de-exito/rskm)

For Meridian, the relevant pattern is to let the operator act on substantiated results while surfacing unresolved cases with the evidence needed to decide.

## Questions for Alex

1. Walk me through Júlia's Monday from opening the workbook to sending the first client update. Which step takes longest? Can you show me a recent example?
2. What should Júlia tell a client when a receipt is awaiting insurer confirmation? What does the team do when an installment disappears from the next snapshot?
3. For the Aurora fleet installment, what should Júlia do today? Who owns the next step, and when would you want it escalated?
4. For the Atlântica Portos dispute, how would Júlia confirm the correct installment? What could a tool prepare before she confirms it?
5. If we could improve one step by next Monday, what would you want Júlia to be able to do in the demo?

## Candidate demo and submission

One candidate is a weekly review for a single client group. Júlia would compare snapshots, inspect the workbook rows and changes behind each proposed action, and review ambiguous cases before preparing a client update. Use the fleet extension, property receipt, and cargo dispute as acceptance examples if Alex confirms this is the right workflow.

The brief budgets 3–4 hours and asks for an English submission by Saturday, December 5, 2026.

- A link to a working build with whatever the reviewers need to try it
- The code in a repository shared with `aletocar`
- A short write-up explaining the problem and solution
- A demo for Alex of 10 minutes or less
