# Phase 1 publication scope

On 2026-11-28, the developer narrowed the previously approved Phase 1 publication scope to 17 files: `README.md`, `.gitignore`, `.env.phase1.example`, `compose.yaml`, `.github/workflows/phase1.yml`, and the 12 reviewed files under `backend/`. The workflow builds from `backend/`, runs only that directory's tests, and uses the root Phase 1 Compose file.

Legacy Flask/MySQL source, HTML/CSS, SQL and container files remain local pending confirmation of authorship and third-party permissions. The notebook also contains rendered review data with unresolved redistribution rights. ABSA and summarization code, their local tests and tools, and the evaluation directory stay local while code ownership and review-text provenance are confirmed. The full evaluation directory includes cases, holdout reviews, copied text in prediction and benchmark outputs, the history report and reproducibility checksums. These files are preserved locally.

Development plans, prompts, governance records, engineering documentation, `docs/` and the legacy `.env.example` stay local. Codex can continue to use these files in the working tree. The public README covers implemented functionality, local startup and verified results. Selective public technical documentation is deferred to Phase 10. See the local-only legacy audit (excluded; public limitations: [data card](ai/DATA_CARD.md)) for reuse conditions and [Phase 1 evidence](reports/TEST_REPORT.md) for verification limits.

The developer manages Git operations. Ignore rules do not remove paths already in the index. Review the exact staged set and unstage any excluded paths before publication.

The developer confirmed a successful push to `main` at `3d99760` with exactly the 17 approved files, and a hosted GitHub Actions pass. This closes Phase 1 publication. It does not extend publication approval to new Phase 2 files.

## Phase 2 publication audit

The reviewed candidate set is the original 17 paths plus 13 Phase 2 backend paths covering Alembic, application modules and the Phase 2 test. The existing public workflow uses only public files. Phase 2 tests requiring PostgreSQL/Redis endpoints skip when those endpoints are not configured. The private Compose test override and all project records stay local. The developer approved Phase 2 completion and retains control of staging and publication.

The developer confirmed the Phase 2 publication and hosted CI pass for `c9ea1d56dc261ff48a0a69d0c139541133d2760e` on `main`.

## Phase 3 publication audit

The developer approved Phase 3 completion after independent Windows validation on 2026-11-28. The proposed publication delta is nine modified tracked files and nine new backend files (six ingestion modules, one migration, one test and one synthetic CSV fixture); the candidate repository would contain 39 public files. Phase 3 publication and hosted CI passed at `9a5ec4a809ddd9d0a3819773a6179ba8b0529170`, developer confirmed. Hosted CI did not run the private live integration suite. The private `scripts/validate_phase3.cmd` and `docs/phase2-test.compose.yaml` remain local. The public workflow's ordinary pytest run skips the live Phase 3 test when its disposable environment variables are absent, so it does not execute the private override or provide hosted live integration evidence. Its Compose smoke uses only published files. Do not describe a future hosted pass as a Phase 3 live integration pass.

Legacy NLP, evaluation data, credentials, private documentation and other previous exclusions remain unchanged. Review the exact staged diff before publishing; approval of phase completion does not itself publish these files.


Standalone Phase 4A helpers, compatibility wrappers, tests, local validation/configuration and generated runtime reports remain local-only under existing NLP/private publication restrictions. The new helper paths are explicitly ignored. No Phase 4A publication approval or Git operation is implied by implementation.

## Phase 6–8 publication review

The developer approved Phase 6 and Phase 7 on 2026-12-02 and accepted Phase 8 technical implementation and its documented quality limitations on 2026-12-02. For the combined Phase 6–8 publication, include the backend implementation, migrations, frozen synthetic fixtures, focused tests, prompt registry, and only the reviewed documentation/evidence allowlisted in `.gitignore`.

The selected documents are project architecture/API/database references, the Phase 6/7 implementation records, Phase 8 rubric/model card, phase status and test report, the synthetic Phase 6 retrieval/answer examples, and Phase 8 baseline/trace report. They were scanned for credential-like values before staging. Keep raw provider diagnostics, captured HTTP diagnostics, temporary pytest outputs, the opt-in diagnostic launcher/test, local Gemini tooling, local Compose overrides, legacy NLP source/data, credentials, and unrelated workspace instructions out of the commit. This selective allowlist supersedes the earlier blanket `/docs/` exclusion only for the paths explicitly named in `.gitignore`.

## Phase 10 candidate review, 2026-12-06

Include the root lifecycle/recovery scripts, current AGENTS.md, the reviewed operator, architecture and release documentation, the dataset card and the trimmed synthetic browser recording as candidates for developer review. Preserve the historical publication record. The local Phase 6 raw-generation diagnostic and its companion test, hosted Gemini generator and developer PostgreSQL-port override are explicitly ignored. Do not stage local credentials, archives, original training data, notebook output or model weights. Four historical NLP modules already tracked in Git also match old ignore rules. Their redistribution rights need separate review. No publication has been authorized. [Candidate inventory and gate](reports/RELEASE_REVIEW.md)

## Source ownership and publication preparation — 2026-12-07

The developer confirms all ReviewIQ source code, including `absa.py`,
`absa_component.py`, `nlp_runtime.py` and `summary_component.py`, was originally
developed by the developer or Codex under the implementation plan, with no
knowingly copied third-party source modules. Original project code is licensed
under MIT (LICENSE); THIRD_PARTY_NOTICES.md records external attribution.
This confirmation supersedes earlier source-ownership publication holds.
External weights, uncleared training data, caches and private artifacts remain
excluded. Conditional local-only synthetic-data security acceptance is unchanged;
no production-readiness claim is made. Independent operator reproduction and
hosted CI remain unverified, not newly performed. Publication preparation and
staging are authorized; committing and pushing still require developer approval.
## Published Phase 10 source release — 2026-12-07

The developer-approved source release was published to `main` at `33b28f8`. [GitHub Actions run 13](https://github.com/vivek-pippalla/reviewiq/actions/runs/47772819436) passed on that commit. [MIT](../LICENSE) applies to original project code. [Third-party notices](../THIRD_PARTY_NOTICES.md) identify separate terms. External model weights, uncleared training data and private artifacts remain excluded. The release scope is a conditional local synthetic demonstration. Earlier entries describe historical publication decisions.
