# Meridian Receivables

On Monday, November 9, Carlos needs to know which deadline his insurer has approved. Júlia has the answer, but part of it is in a weekly workbook, part is in an email, and Júlia might be out today. This prototype gives Meridian’s receivables team a way to publish a reviewed client balance and keep the request, evidence, and insurer decision on the installment they belong to.

**[Open the private reviewer demo](https://handle-ruddy.vercel.app)** · Username `aletocar` · Password supplied privately. The hosted demo uses synthetic records. The two views let one reviewer play both sides of the conversation.

## Try the handoff in five minutes

1. **Start as Júlia in Broker view.** If November 9 is staged, expand **Changed or new installments**, **Held back**, and **Missing overdue installments**. Compare the candidate upload with the published date before selecting **Publish update**. If another reviewer has already published it, open the published exceptions and continue.
2. **Switch to Client view.** In Grupo Atlântica, open fleet policy **MOCK-FLT-001, installment 5**. Read the approved due date. If there is no pending request, choose **Request an extension**, ask for November 30, and explain that funds will be available November 25. The client can now point a teammate to the exact obligation.
3. **Switch back to Broker view.** Open the same installment and choose **Log insurer follow-up**. Enter a sample message such as “Can you extend installment 5 to November 30? The client’s funds will be available November 25.” This records what the broker asked. In this demo the broker contacts the insurer separately.
4. **Read the case as Rafael covering for Júlia.** Find the client’s reason, the latest recorded request to the insurer, and the approved due date. Check the installment from Client view again. Carlos should be able to distinguish his requested date from the date he can rely on today.

The hosted instance persists reviewer actions. For an independent replay with the supplied challenge workbooks, use the local setup below. Use synthetic workbooks and test PDFs in the hosted demo.

## What changed after talking to Alex

Alex estimates that compiling, filtering, and emailing spreadsheets takes roughly two team-days per week. Júlia repeats the work for each group and sometimes rebuilds the report on Thursday. Then a client replies about “the fleet policy.” One client company has roughly twenty of those. A faster spreadsheet export would still leave Júlia reconstructing the conversation.

| What Alex needed | What I built or chose |
| --- | --- |
| Let Júlia check changes before Carlos acts on them. | Stage the upload, compare installments, preserve ambiguous rows for review, and publish a group-specific client view. |
| Let someone cover for Júlia without asking Carlos the same question twice. | Anchor the conversation to the installment. Capture why the client needs the extension and the actual text of the insurer follow-up. Keep approvals and protocols in the history. |
| Tell Carlos what is actually payable. | Show the approved date alongside a pending request. Keep refunds separate from debt. A submitted receipt can be reviewed for full payment, partial payment, or the wrong installment. |
| Help the team decide what to chase in the morning. | Provide an 8 a.m. Brasília digest preview. Alex delegated the escalation threshold. The demo flags an open, unanswered extension within three calendar days of the approved deadline. |

**The case that shaped the design.** In the original exercise, Aurora approved November 15 under protocol AUR-2026-118843. Carlos asked for November 30 because his funds release November 25. The November 9 workbook records a November 5 follow-up. Alex explained that Rafael still has to check Júlia’s inbox or the insurer portal for a later reply and the exact wording. The workbook holds only the latest extended date. The interface distinguishes recorded approvals from the total that only the insurer can confirm.

## Where automation helps and where the broker decides

The prototype automates repeatable workbook comparison. The second snapshot inserts a column, some installment identifiers repeat, and row order changes. The importer reads by header, preserves policy prefixes and leading zeros, and compares insurer, policy, endorsement, and installment. Conflicting rows remain available for review with their source row numbers.

A client’s email about a disputed cargo amount has two plausible installment matches. Attaching it automatically would give the next teammate a confident-looking history on the wrong case. Starting the request from a specific installment removes that guess. Similarly, an uploaded receipt gives Júlia evidence to verify. Insurer confirmation or a paid workbook status supports showing payment as confirmed.

## Evidence and pilot success

The original snapshots were profiled locally. November 2 contains 1,452 installment rows and November 9 contains 1,467. Among 1,342 keys with exactly one row in each file, 53 changed from open to paid, six from open to cancelled, and 43 changed current due date. These figures describe the challenge workbooks. The smaller hosted dataset makes individual decisions easy to inspect.

For a first pilot, I would compare the time Júlia spends preparing one group’s update with her current process, then ask a covering teammate to explain one live case without contacting the client for information already supplied. Alex confirmed what that teammate needs. Time saved and adoption still need to be measured in use.

## Run locally

Use Python 3.10 or newer and keep the original workbooks outside the repository.

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 local_demo.py \
  --baseline "$HOME/Downloads/meridian-receivables-2026-11-02.xlsx" \
  --current "$HOME/Downloads/meridian-receivables-2026-11-09.xlsx"
```

Open `http://127.0.0.1:8765`. The client view is at `/client`. Local writes use `.meridian/state.json`. For a fresh session, pass `--state .meridian/second-demo.json` with an unused filename. In the supplied workbooks, the fleet example is Aurora policy `01.18.0004471`, installment 5.

## Deployment and scope

The hosted prototype runs Flask on Vercel with PostgreSQL persistence. Configure `MERIDIAN_DEMO_PASSWORD` and `DATABASE_URL` (or `POSTGRES_URL`) in the deployment environment. Publish a synthetic baseline and stage the next snapshot to prepare a fresh demo.

The shared reviewer login permits role switching. Client responses are scoped by group and use an explicit field list. A customer rollout would require individual identities and organization permissions. The digest is a preview. Insurer outreach and verification remain with the broker.
