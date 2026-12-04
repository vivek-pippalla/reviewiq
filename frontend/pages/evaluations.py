from __future__ import annotations

import streamlit as st

from frontend.api_client.schemas import EvaluationPageDTO
from frontend.components.common import page_controls, page_cursor, perform
from frontend.session import client

SUITE_NAME = "core_regression_v1"


def render() -> None:
    st.title("Evaluation")
    st.write(
        "Inspect persisted regression runs, sample counts, run hashes and measured outputs."
    )
    with client() as api:
        with st.form("submit_evaluation"):
            st.write(f"Frozen suite: `{SUITE_NAME}`")
            confirm = st.checkbox("Run the frozen regression suite")
            submitted = st.form_submit_button("Submit evaluation", type="primary")
        if submitted:
            if not confirm:
                st.error("Confirm before submitting an evaluation job.")
            else:
                response = perform(
                    lambda: api.post_raw(
                        "/api/v1/evaluations/runs", {"suite_name": SUITE_NAME}
                    )
                )
                if response:
                    st.success(
                        f"Evaluation queued · {response.get('evaluation_run_id')} · {response.get('state')}"
                    )
        st.markdown("### Controlled failure demonstration")
        st.caption(
            "Runs one fixed repository fixture with a deliberate expected/observed mismatch. "
            "It is separate from the frozen core regression suite."
        )
        with st.form("failure_demonstration"):
            demo_confirm = st.checkbox("Run the fixed failure demonstration")
            demo_submit = st.form_submit_button("Run failure demonstration")
        if demo_submit:
            if not demo_confirm:
                st.error("Confirm before submitting the demonstration.")
            else:
                demo = perform(
                    lambda: api.post_raw(
                        "/api/v1/evaluations/demonstrations/failure", {}
                    )
                )
                if demo:
                    st.success(
                        f"Failure demonstration queued · {demo.get('evaluation_run_id')} · {demo.get('state')}"
                    )
        st.button("Refresh evaluation runs", key="refresh_evaluation_runs")
        runs = perform(
            lambda: api.get(
                "/api/v1/evaluations/runs",
                EvaluationPageDTO,
                {"limit": 50, "cursor": page_cursor("evaluation_runs")},
            )
        )
        if runs is None:
            return
        if not runs.items:
            st.info("No evaluation runs have been recorded.")
            return
        st.dataframe(
            [
                {
                    "Run ID": str(run.id),
                    "Run type": "Controlled demonstration"
                    if run.suite_name.endswith("_failure_demo")
                    else "Regression",
                    "Suite": run.suite_name,
                    "Version": run.suite_version,
                    "State": run.state,
                    "Cases": run.case_count,
                    "Passed": run.passed_count,
                    "Failed": run.failed_count,
                    "Created": run.created_at.isoformat(),
                }
                for run in runs.items
            ],
            hide_index=True,
            width="stretch",
        )
        page_controls("evaluation_runs", runs.next_cursor)
        choices = {f"{run.id} · {run.state}": str(run.id) for run in runs.items}
        chosen = st.selectbox("Inspect a run", list(choices))
        selected = next(run for run in runs.items if str(run.id) == choices[chosen])
        with st.expander("Run evidence and hashes", expanded=True):
            st.json(
                {
                    "dataset_hash": selected.dataset_hash,
                    "config_hash": selected.config_hash,
                    "model_hash": selected.model_hash,
                    "prompt_hashes": selected.prompt_hashes,
                    "case_count": selected.case_count,
                    "passed_count": selected.passed_count,
                    "failed_count": selected.failed_count,
                    "metrics": selected.metrics,
                    "error_code": selected.error_code,
                },
                expanded=False,
            )
            if selected.suite_name.endswith("_failure_demo") and selected.metrics:
                st.warning(
                    "This is a controlled demonstration result, not a regression result."
                )
                st.write("Failed check and safe diagnostic")
                st.json(selected.metrics.get("failed_cases", []), expanded=True)
        st.info(
            "The regression suite validates fixtures and invariants; it does not measure independent human quality labels."
        )
