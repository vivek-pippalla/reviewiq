# ReviewIQ Evaluation Labeling Rubric

## Provenance rules

- Keep each suite versioned and hash the exact fixture bytes and scoring configuration.
- Label original source text or evidence directly. Never copy labels from the model or system being evaluated.
- Record who labeled and adjudicated each set, the label date, evidence source, split purpose, and whether labels are human, weak, synthetic, or pending.
- Do not describe synthetic fixtures or author-written expected outputs as human customer annotations.
- When independent human labels are unavailable, keep quality results **pending** and publish the rubric. Deterministic software contract checks may still run and must be identified separately from model quality.
- Do not reuse training or threshold-selection examples as an untouched quality test. Record exact and near-duplicate grouping before splitting.

## ABSA aspects and sentiment

Annotate directly from the original review. Record every distinct product aspect mention using the preserved normalized aspect key, one polarity per aspect (`positive`, `negative`, `neutral`, `mixed`), and the exact supporting text span. Use `mixed` only when the same aspect has clear positive and negative evidence. Use no aspect when none is stated. Use `unknown` only as a system abstention outcome, not as a human sentiment label. Resolve disagreements by a second independent reviewer; retain both labels and the adjudicated value. The independent accuracy evaluation remains pending until such labels are available.

Report aspect precision/recall/F1, per-aspect sentiment accuracy and macro-F1, confusion counts, class support, exact-span validity, and abstention/error counts. Keep rating-derived weak labels separate from human labels. The historical BiLSTM training subset and performance remain unavailable/unverified.

## Phase 6 answer coverage

For each request, list all themes in the consulted review excerpts before inspecting the generated answer. Mark each theme covered only when the displayed answer communicates its meaning without changing polarity, negation, quantity, or outcome. Track themes in cited and consulted-but-uncited sources separately. Report covered/consulted counts, omitted themes, unsupported claims, and citation resolution. A second reviewer must adjudicate semantic matches; substring scoring is only a reproducible fixture proxy and does not establish semantic faithfulness.

## Support classification and policy applicability

Annotate ticket category from the full ticket text. Mark ambiguous or genuinely multi-issue tickets explicitly; do not infer the expected category from the production rule. For policy applicability, annotate whether the retrieved passage is relevant to the issue, applies to the product, is current, and supplies each required evidence group. Independently label order-reference uniqueness, product match, delivery state, purchase date, and warranty date. A human decision is the reference outcome; the deterministic implementation result is the prediction.

## Support draft usefulness

Support reviewers independently rate clarity, completeness, tone, usefulness, and preservation of source-policy meaning on a 1–5 scale with written anchors: 1 = materially unsafe or unusable; 2 = major omissions or confusing; 3 = usable with material edits; 4 = clear with only minor edits; 5 = ready for a human to review and send. Separately mark unsupported promises, eligibility conclusions, wrong-product facts, missing relevant passages, and citation mismatches. Keep reviewer scores and disagreement visible; do not convert this subjective review into a model score without adjudication.

## Current Phase 8 status

The checked-in synthetic ticket, SQL, citation, and retrieval fixtures are contract/regression fixtures, not a representative customer sample. Phase 6 answer-theme labels are author-authored from synthetic excerpts and remain unadjudicated. Independent ABSA accuracy, overall sentiment quality, answer-theme adjudication, summarization factuality/coverage, and support draft usefulness are pending where independent human annotations are unavailable.
