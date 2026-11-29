# Meridian Receivables

## Tech stack

- **Frontend:** HTML, CSS, and vanilla JavaScript.
- **Backend:** Python and Flask. openpyxl reads Excel workbooks, and psycopg connects to Postgres.
- **Hosting and storage:** Vercel and Supabase Postgres. The hosted demo uses a shared, password-protected reviewer login.

## The issue

Meridian's receivables team rebuilds a weekly Excel report, filters it for each client, and emails separate copies. When a client replies about an extension, receipt, or disputed amount, the team has to match the message to an installment and reconcile it with the insurer's latest decision. A teammate covering for Júlia may have to reconstruct the case from her inbox or ask the client to repeat details.

## How the demo works

- **Review and publish.** The broker uploads a workbook and sees changed or new installments, held rows, and missing overdue installments before publishing. The client sees only their group's published ledger. Cases are attached to individual installments, so conversations stay linked across workbook updates.
- **Cover an open case.** The broker sees the approved due date and protocol, requested date, client's reason, latest recorded insurer follow-up, owner, and next action. The app keeps pending dates separate from approved dates. The 8 a.m. digest preview includes owners for cases that need attention.
- **Case Assistant.** Gemini 3.5 Flash-Lite uses the selected mock installment and recent case notes to brief a covering broker, draft a client update, or compare candidates for a sample cargo dispute. Evidence links point to the ledger or the installment timeline. The broker reviews the output and makes any case decisions. The assistant sends no messages and receives no attachment contents.
- **Handle receipts and payment slips.** A client can attach a receipt to an installment and request a replacement payment slip. A newly submitted receipt stays under review until the broker records the insurer's decision. The broker can record a partial payment or flag a receipt for the wrong installment. Insurer contact still happens in the portals and by email.

### Workbook validation and publishing

| Situation | What the demo does |
| --- | --- |
| Unrelated Excel file or incomplete template | Rejects a workbook that lacks the `Receivables` sheet, a valid `Snapshot: DD/MM/YYYY` date on row 2, or the required headers on row 4. Column order can change. Blank rows and the `TOTAL` row are skipped. A rejected upload leaves both the published and staged workbooks in place. |
| Older or replacement workbook | Rejects a snapshot older than the published one. A workbook that passes the file checks and has the same date or a later one replaces the staged upload. The client ledger keeps its published values until a broker selects **Publish update**. |
| Duplicate or inconsistent row | Matches installments by insurer, policy, endorsement, and installment number. Holds duplicate keys, invalid or missing identity fields, unknown payment statuses, unreadable BRL amounts, and inconsistent dates. The current due date must match the extension when supplied, otherwise the original date. An extension earlier than the original date is held. |
| Existing installment changes owner | Holds a known installment when the group or policyholder tax ID changes, so the broker can verify ownership before a different group sees it. |
| Plausible but wrong value | A valid-looking amount or status can pass validation. For a matching installment, the review shows before-and-after values for amount, payment status, and current due date. The broker checks the source and decides whether to publish. The demo also permits publishing a staged workbook with zero accepted rows. |
| Previously open overdue installment disappears | Flags it under **Missing overdue installments**. After publication, a known held or missing installment can remain visible with its last accepted values and an **Under review** label. Absence from the workbook leaves payment and cancellation unverified. |

### Ledger filters and decisions

- **Client scope and balances.** The ledger shows the demo group's published installments. Client view excludes internal follow-ups and ownership history. Overdue and upcoming totals use positive, open installments that are clear of workbook review. Overdue means before the demo date, and upcoming covers that date through 30 days out. Open negative amounts appear separately as credits. An open installment with a receipt awaiting verification still counts toward the relevant balance.
- **Payment evidence.** A submitted receipt leaves payment unconfirmed. The broker records full insurer confirmation, partial payment, or wrong installment. Full confirmation changes the displayed status to **Paid**. A published workbook can also report an installment as paid. The client can have one receipt awaiting review and one outstanding replacement slip request per installment.
- **Extensions and follow-up.** One extension request can be pending per installment. The requested date must be after the effective approved due date. A broker records an approval or decline with a new insurer protocol. A pending request leaves the approved date in effect. The digest preview flags follow-up after four days without a recorded request or follow-up, and escalates an open pending case when the approved date is within three calendar days.
- **Ambiguous disputes.** If a cargo dispute names a company but leaves two plausible installments and gives no policy number, the broker confirms the exact installment before changing the amount or attaching a case. The app uses explicit workbook rules and keeps insurer verification with the broker.

## What aletocar should test

1. Open the [hosted demo](https://handle-ruddy.vercel.app) and sign in as `aletocar` with the password provided privately.
2. In **Broker view**, expand the three sections under **Review workbook before publishing**. The demo starts with the November 2 mock workbook published and the November 9 update staged. Expect **3 changed or new installments, 1 held row, and 1 missing overdue installment**. Leave the update staged, then switch to **Client view** and check that it still shows the November 2 ledger. If a prior reviewer has already published the update, open **Published workbook exceptions**.
3. In **Broker view**, open **MOCK-FLT-001, installment 5**. In the starting state, **15 November** is approved and **30 November** is pending. Find the client's reason, what Júlia asked the insurer, and when to follow up or escalate. To try the handoff, select **Transfer ownership**, choose **Rafael**, and check the owner in the **8 a.m. team digest preview**. Use **Log insurer follow-up** to record a sample request while the case is pending.
4. On that same fleet installment, select **Case Assistant → Brief me** and follow an evidence link. Check that it keeps the approved date and pending request distinct and tells you what still needs verification. Then select **Draft a client update** and review the draft.
5. Open **MOCK-CAR-003** and select **Compare candidate installments**. The assistant should show both plausible installments, leave the match unresolved, and suggest a question to confirm the exact installment. Use only mock notes with the assistant.
6. To try receipt review, submit a fictitious test PDF on an open mock installment in **Client view**. Return to **Broker view** and check that the receipt is under review while payment remains open. Use a mock insurer decision if you want to try the confirmation step. Case actions change the shared demo state.

The Case Assistant shares a **30-request allowance** across demo sessions for **seven days from the first request**. The server reserves a request before calling Gemini, so an upstream error also uses one. Configure the Gemini key as the Production secret `GEMINI_API_KEY`. To change the cap or window, set `CASE_ASSISTANT_MAX_REQUESTS` or `CASE_ASSISTANT_DAYS` and redeploy. A cap of `0` disables the assistant.

## Evidence and pilot success

**Observed workbook changes.** The original November 2 workbook had **1,452** installment rows and the November 9 workbook had **1,467**. The chart shows changes among the **1,342** installment keys with exactly one row in each workbook. An installment can appear in both a payment status category and the due-date category.

```mermaid
xychart-beta horizontal
    title "Observed changes from November 2 to November 9"
    x-axis ["Open to paid (53)", "Open to cancelled (6)", "Current due date changed (43)"]
    y-axis "Installments" 0 --> 60
    bar [53, 6, 43]
```

**Verified demo and handoff.** The hosted mock comparison produced three changed or new installments, one held row, and one missing overdue installment. The staged update stayed out of the client ledger, and the published data persisted across browser sessions. Alex confirmed what a covering broker needs for the fleet handoff. Local checks verified that the installment shows the approved date, pending request, client context, and latest insurer follow-up, and that ownership can transfer to Rafael.

**Illustrative weekly time savings.** Alex estimates the current compiling, filtering, and emailing workflow takes about two days per week. Assuming eight hours per day, that is roughly **16 team hours**. If a pilot brings that same workload to **6 hours**, the team saves **10 hours per week**, about **63%**. The six-hour figure is a pilot target.

```text
Weekly team hours for workbook preparation and client distribution
Each █ represents one hour. Shorter is better.

Current estimate  16 h  ████████████████
Pilot target       6 h  ██████
```

| What the pilot still needs to measure | How to measure it |
| --- | --- |
| Time saved | Log total team minutes spent preparing, reviewing, and distributing each weekly workbook. Track upload-to-publish time separately to see where the time changes. |
| Handoff quality | Give a covering teammate five cases and count how many they resolve without asking the client to repeat information already on record. Track cases still waiting for an insurer response separately. |
| Accuracy | Count corrections after publication and audit receipt-driven changes to Paid for recorded insurer confirmation. |
| Weekly overdue trend | Report counts and BRL totals for newly overdue, resolved, and still overdue installments using the same weekly cutoff. Break out confirmed payments, approved extensions, and cancellations. Keep held or missing rows open for review until verified. |
