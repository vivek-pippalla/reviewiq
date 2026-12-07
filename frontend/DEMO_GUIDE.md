# ReviewIQ demonstration guide

This guide uses the single Streamlit UI. The supplied review file and text documents are synthetic. API permission checks and saved workflow state remain authoritative.

## Start the local demo

1. Follow the [Windows startup guide](../docs/development/LOCAL_STARTUP.md) and run `.\setup.ps1 -Demo`. Open http://127.0.0.1:8501. Use the three passwords you supplied for the admin, analyst and support accounts.
2. As admin, create products with external IDs `headphones-a` and `speaker-b` in **Products & reviews → Catalog**. Copy the headphones product UUID.
3. Seed the synthetic warranty order once. Replace the placeholder UUID with the catalog value and choose dates covering the demonstration day. This runs the repository seed inside the API container.

```powershell
$product = '<headphones product UUID>'
Get-Content -Raw backend/scripts/seed_mock_orders.py | docker compose --env-file .env.reviewiq-local -p reviewiq-local -f compose.yaml exec -T api python - --product-id $product --reference DEMO-WARRANTY-1 --purchase-date 2026-01-10 --warranty-end 2027-01-10
```

## Interview demonstration and recording outline

The [24-second release capture](demo/release-walkthrough.webm) shows the cited battery answer and rejected draft history in the restored application. For a longer interview demonstration, start after signing in, with synthetic accounts and the two documents available. A short recording can follow these four scenes.

1. Show one imported battery review, its source ID, the versioned enrichment and the completed indexing job. Compare a SQL count with a product-scoped qualitative question. Open the cited review and read the matching words.
2. Show the approved warranty version and a document search. Open the passage and identify the stored source and chunk.
3. Open a synthetic support ticket for that product. Generate its draft, compare the passages with the approved documents, then make a human decision. Show the revision, reason and audit timeline.
4. Close on the separate frozen 48-case result, then the release report. Name the open human assessment and dependency limitations. Keep passwords, settings and bearer tokens off screen.

## The 11 browser steps

1. Sign in as `analyst@demo.invalid`; in **Products & reviews → Upload reviews**, select `frontend/demo/reviews.csv` and submit it.
2. Inspect the accepted job, then refresh until it is terminal. Review accepted, duplicate, rejected, and conflict counters and row error codes returned by the API. In **Review records**, search for `battery`, select a review, and explicitly queue enrichment; importing reviews does not automatically run enrichment.
3. In **Overview**, submit the pipeline/date filters. Inspect SQL-backed sentiment totals and per-aspect complaints with their numerator and denominator.
4. Select both products and load the comparison. Use the aspect filter in the overview page where a narrower comparison is useful.
5. In **Customer intelligence**, ask `Review counts` to inspect the typed SQL result. Then ask `Why do customers mention battery problems?` with the exact battery-related aspect key shown in Review records. SQL questions are immediately available. After review import/enrichment, sign in as admin and select **Index pending reviews** on Products & reviews. This queues one idempotent background job that indexes at most 20 reviews. Refresh its status and indexed count, then ask the supported battery question again and inspect the review citation.
6. Sign out, sign in as admin, then upload `frontend/demo/warranty_policy.txt` as a global `warranty` document and `frontend/demo/troubleshooting.txt` as a global `troubleshooting` document. Wait for each job and approve its ready version in **Knowledge library**.
7. In **Knowledge Q&A**, ask `What details should a support agent check for a warranty request?`; expand the retrieved evidence to inspect its source passage. Ask `Which country is this product manufactured in?` and confirm the API returns insufficient evidence.
8. Sign out and sign in as `support@demo.invalid`. Create a ticket for `headphones-a` with text such as `My headphones battery will not hold a charge. Please review warranty coverage.` and order reference `DEMO-WARRANTY-1`.
9. Open the ticket, classify it, review retrieved evidence, and generate a grounded draft. The page displays the complete text and citation passages.
10. Edit the opening/closing wording while preserving each retrieved source passage exactly, then approve the displayed revision. Create a **separate ticket**, classify it, generate a draft, and reject that revision with a reason. Generate the next revision and inspect the unchanged rejection, linked parent revision, actor, and audit events in ticket history.
11. Sign in as admin. In **Evaluation**, inspect runs and hashes, submit `core_regression_v1` if needed, and run the clearly labeled fixed failure demonstration. Confirm the demo run reports its intentional failed check and does not alter the frozen suite. In **Operations**, filter the read-only global audit timeline by action/resource and inspect actor, time, and resource identity.

## New Phase 9 acceptance checks

These checks exercise only the newly added controls; they do not repeat the original walkthrough. The initial disposable demo had 10 indexed reviews. To see a successful indexing pass, import one new synthetic review with a unique external ID, queue its existing enrichment action, then sign in as admin and select **Index pending reviews**. Refresh the displayed job until terminal and confirm its indexed count. Return to Customer intelligence and ask `Why do customers mention battery problems?` with the exact aspect key shown for the enriched review (for example, `battery_life`); inspect the returned source excerpt and review citation.

In **Operations**, filter the global timeline by action `review_index.succeeded` and confirm actor, timestamp, job identity and safe indexed count. In **Evaluation**, run the separate **Controlled failure demonstration**, refresh the run list, and inspect the deliberately failed check and diagnostic. Confirm its suite name identifies the demonstration and the earlier `core_regression_v1` result remains unchanged.

The final screenshot index includes the successful indexing job, cited answer, global audit timeline and controlled failure demonstration.

## Browser tooling

The historical Chromium script writes captures and contains assertions for earlier UI states. Use the steps above on a disposable project for a current walkthrough. Preserve the indexed screenshots.

## Verification notes

- Use a separate browser profile/session to check that analyst and support navigation, tokens, and page state do not cross sessions. Sign out in each profile and confirm the sign-in screen appears; wait for token expiry to inspect the expired-session message.
- Keyboard users can navigate Streamlit's built-in forms, tables, tabs, buttons, and checkboxes. Approval requires a separate confirmation and shows the exact current revision before submission.
- Narrow layouts use the native Streamlit layout. Tables can scroll horizontally; no custom CSS or component framework is used.
- Developer-supplied manual evidence covers the original Phase 9 journeys, keyboard navigation, narrow viewport, session expiry, isolation, role enforcement, and sign-out. On 2026-12-04 the developer confirmed the indexing, cited answer, global audit and controlled failure checks.
- Streamlit has no server-side logout/revocation endpoint in the current API. Sign out removes the token from that browser session; server authorization still runs on each API request and tokens expire according to FastAPI's configured lifetime.

## Screenshots

The [screenshot index](demo/screenshots/README.md) lists 18 manual captures. The frozen suite recorded 48 passes and zero failures. The separate demonstration completed with one deliberately failed case.

