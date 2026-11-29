# Meridian Receivables

Private working notes for the Handle Forward Deployed Engineer take-home. Meridian Insurance Brokers is a fictional Brazilian broker. The exercise takes place on Monday, November 9, 2026.

## Problem we're investigating

Alex Moraes runs receivables. The team compiles insurer portal and email reports into a weekly workbook, then follows up with clients about open installments. The Atlântica email thread shows how quickly the workbook and the conversation can diverge. A receipt can be waiting for insurer confirmation, an extension can be approved for a date the client cannot meet, and a dispute can refer to several plausible installments.

Alex estimates that Meridian spends roughly two days per week compiling, filtering, and emailing client spreadsheets. The team rebuilds the report every Monday and sometimes again on Thursday, checks changes by eye, and then matches replies in mixed-policy email threads to specific installments. Alex wants clients to ask for extensions on the exact installment, with the conversation available to the whole receivables team and the insurer's decision visible to the client.

## What we have reviewed

| Material | Status |
| --- | --- |
| November 2 and November 9 receivables workbooks | Profiled and compared locally |
| Atlântica client email thread | Reviewed against both snapshots |
| Alex's video | Pending |
| Chat with Alex | Upload review, client boundaries, extension workflow, and receipt verification confirmed |

Challenge materials and customer correspondence are kept outside this repository.

### Monday workflow confirmed by Alex

1. Júlia opens the new workbook and filters by `Group` for one client.
2. She logs into insurer portals to double-check open and overdue rows, then records her initials and the date in `Checked By`.
3. She copies the client's rows into a separate workbook, removes internal notes, `Checked By`, and `Sent to Client On`, then tidies the client copy.
4. She emails the workbook to the client's finance team, fills in `Sent to Client On` in the internal workbook, and repeats for the next client.

The rebuild repeats the filtering, visual comparison, and sending. The fleet case shows why client questions are hard to resolve afterward. An email saying “the fleet policy” could refer to roughly twenty policies for Ferrovias. Alex wants the client to start the request from the installment itself.

### Workbook comparison

| Snapshot | Installment rows | Open | Paid | Cancelled |
| --- | ---: | ---: | ---: | ---: |
| Nov 2 | 1,452 | 1,413 | 27 | 12 |
| Nov 9 | 1,467 | 1,369 | 80 | 18 |

The comparison uses insurer, policy number, endorsement, and installment as a candidate identity. Preserve letter prefixes and leading zeros in policy numbers. There are 1,342 keys with one row in each snapshot, including 53 changes from open to paid, 6 from open to cancelled, and 43 current due date changes. There are 112 keys only in the new snapshot and 91 only in the prior snapshot. Treat a missing row as absent from the report until its disposition is verified.

Ten keys present in both snapshots have more than one row on at least one side. Keep those rows visible for review and preserve their workbook row numbers. Normalize localized BRL amounts, day-first dates, and group-name variants. Flag broken current due dates, preserve installment zero, and resolve columns by header because the second workbook adds a `Days Overdue` column. Workbook order can change from week to week.

### Atlântica cases

- **Fleet installment 5.** Aurora policy `01.18.0004471`. The insurer approved an extension to November 15 under protocol `AUR-2026-118843`. The client requested November 30 and says funds release November 25. The November 9 workbook still shows the installment as open. Alex confirmed the insurer has yet to respond to the November 5 follow-up and wants Júlia to chase it again on November 9. Júlia owns the case because she started it. A teammate should be able to take over from the history if she is out. Carlos should see the approved due date, the pending request, and what was asked and answered.
- **Property installment 4.** The email reports a payment and an attached receipt. A strong workbook match was still open on November 2 and changed to paid after insurer confirmation on November 4. Retain the distinction between a client-reported payment, receipt received, and insurer confirmation.
- **Cargo amount dispute.** The client corrected the entity to Atlântica Portos, and there are two plausible installment rows with purchase-order dispute notes. One records that the insurer supplied a breakdown on November 6 and confirmed the amount. The email gives no policy number, so the exact installment still needs confirmation.

## What we learned from Handle

- Handle combines a System of Record for insurance records with agents for quoting, payment validation, collections, reconciliation, and claims. The walkthrough shows an agent surfacing a vehicle trim exception for broker review while other quote results are already available. [Handle walkthrough](https://www.youtube.com/watch?v=4522ml1Tc6A)
- Organization settings manage insurer credentials and system connections. Agent settings expose controls such as schedules, collections eligibility rules, and channel instructions. Handle documents saving a policy-number mapping rule per insurer portal for payments in SICAS. [September product update](https://usehandle.ai/es/novedades/product-update-2026-09-15)
- Handle publicly describes AWS, managed PostgreSQL, and a BigQuery data lake. The earlier architecture exercise proposed queues, workers, and structured configuration with free-text instructions as ways to reproduce the visible behavior. Handle's configuration storage format, including whether it uses Markdown, and its execution architecture remain unverified. [Security documentation](https://usehandle.ai/es/seguridad) · [September product update](https://usehandle.ai/es/novedades/product-update-2026-09-15)
- Handle's Pimsa case reports a 9.6-minute median to comparison, a quote on 94.5% of requests, and a quote on 66% of portal attempts. In RSKM, 26 of 129 contacted installments were paid after outreach, 23 before the due date. The RSKM study had no comparison group. [Pimsa](https://usehandle.ai/es/casos-de-exito/pimsa) · [RSKM](https://usehandle.ai/es/casos-de-exito/rskm)

For Meridian, the relevant pattern is to let the operator act on substantiated results while surfacing unresolved cases with the evidence needed to decide.

## Questions for Alex

Alex confirmed that a link should replace emailed workbooks. Júlia needs to see changes and held rows before publishing. Carlos should see installments filed under Atlântica, including the Atlântica policies of Terminal Portuário Sul. That company also appears under Serra Verde, whose policies remain outside the client view.

We assumed that Excel download can wait and that the portal can display last published values labeled **Under review** for held rows or missing overdue installments. Installments with a conversation retain a route to that conversation even when the row drops out of a later upload.

Alex asked to prioritize receipt verification and expired payment slip requests. A submitted PDF waits for insurer verification. Júlia can record a partial payment or wrong-installment outcome, and a payment is shown as confirmed only after she records full insurer verification or the workbook reports it paid. For team adoption, Alex wants one 8 a.m. Brasília-time summary of requests and installments requiring attention. He also asked to include the next 30 days and to show refunds as credits outside debt totals. A client change summary is a future option because Carlos has yet to validate it.

## Local demo

Build a small weekly receivables review around two roles. Júlia compares the new and previous snapshots for Atlântica and reviews a client-facing update. Carlos sees the relevant installments and starts a request from a specific row. Júlia records the insurer's decision and protocol in the installment thread so another teammate can take over. A new request leaves the approved due date in effect. The extension history shows recorded insurer approvals and identifies any unknown prior history.

Demo the Aurora installment through the historical November 9 state. Show the original request for November 30, the insurer's November 15 approval, and the reopened request still awaiting a response. Switching to the next snapshot should preserve the installment conversation. The client view should expose only the client's records and deliberately selected fields. Confirm the access and delivery model with Alex before treating it as a requirement.

**Escalation decision for the demo.** Alex has no formal rule and delegated the choice. Flag an unanswered extension request for internal escalation when the approved due date is three calendar days away or closer and the installment is still open. For the Aurora case, Júlia follows up on Monday, November 9. If it is still unanswered on Thursday, November 12, surface it to Alex with Friday still available before the Sunday deadline. The escalation flag leaves the approved date and the insurer request status as recorded.

### Run

Use Python 3.10 or newer. Keep the workbooks outside the repository.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 local_demo.py \
  --baseline "$HOME/Downloads/meridian-receivables-2026-11-02.xlsx" \
  --current "$HOME/Downloads/meridian-receivables-2026-11-09.xlsx"
```

Open `http://127.0.0.1:8765`. The broker view starts with November 2 published and November 9 staged. The **Client view** opens `/client`. Writes are stored in the ignored `.meridian/state.json` file. To run a fresh demo, use `--state .meridian/second-demo.json` or another unused file.

### Walkthrough

1. In **Broker view**, open **Changed or new installments**, **Held back**, and **Missing overdue installments**, then publish the November 9 upload.
2. In **Client view**, search for Terminal Portuário Sul or an installment marked **Under review**. Compare the overdue balance, upcoming installments, and credits.
3. Open Aurora policy `01.18.0004471`, installment 5. Follow the approved and requested dates. Add a message as Carlos, switch to broker view, and record Júlia's follow-up.
4. On a separate open installment, submit a small test PDF as Fernanda. Switch to broker view and review it. Show the partial-payment, wrong-installment, and confirmed-payment outcomes. A replacement payment slip can also be requested and attached to the thread.
5. Open the **8 a.m. team digest preview**. Upload and publish the same workbook again to demonstrate that installment updates preserve messages and PDFs.

This is a local, single-client prototype with a demo role switch. It binds to loopback. The client API filters by group and uses an explicit field list. Real deployment needs authenticated identities and organization permissions. The digest is a preview and the prototype leaves insurer verification and contact to the broker.

### Private reviewer deployment on Vercel

Import the private `datruq/handle` repository from its `main` branch with root directory `./`. The repository sets the Flask preset in `vercel.json`. Use the default build settings.

- Set `MERIDIAN_DEMO_PASSWORD` in the Vercel environment and sign in to the deployed demo as `aletocar`. The password protects the entire preview, including the API and PDF attachments. Anyone with this reviewer password can switch between both demo roles.
- Connect a Postgres database from **Storage**. Supply its connection string as `DATABASE_URL` or `POSTGRES_URL` in the same environment. The app creates its demo table on first use and stores each update in a transaction. Redeploy after adding or changing environment variables.
- After deployment, upload and publish November 2 from **Broker view**, then upload November 9 and leave it staged for the demo. The repository contains no workbook or PDF fixtures. Use only fictitious data and test PDFs.

## Submission

The brief budgets 3–4 hours and asks for an English submission by Saturday, December 5, 2026.

- A link to a working build with whatever the reviewers need to try it
- The code in a repository shared with `aletocar`
- A short write-up explaining the problem and solution
- A demo for Alex of 10 minutes or less
