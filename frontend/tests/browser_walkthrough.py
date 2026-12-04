"""Real-Chromium demo walkthrough for the local Streamlit product UI."""

from __future__ import annotations

import os
import re
from uuid import uuid4
from pathlib import Path

from playwright.sync_api import Page, sync_playwright


ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / "frontend" / "demo"
SCREENSHOTS = DEMO / "screenshots"
URL = os.environ.get("REVIEWIQ_FRONTEND_URL", "http://127.0.0.1:8501")
RUN_ID = uuid4().hex[:10]


def sign_in(page: Page, email: str, password: str) -> None:
    page.get_by_label("Email").fill(email)
    page.get_by_role("textbox", name="Password").fill(password)
    page.get_by_role("button", name="Sign in").press("Enter")
    page.get_by_text(email).wait_for(timeout=30000)


def sign_out(page: Page) -> None:
    page.get_by_role("button", name="Sign out").click()
    page.get_by_label("Email").wait_for(timeout=10000)


def check_with_keyboard(page: Page, label: str) -> None:
    checkbox = page.get_by_label(label)
    checkbox.focus()
    checkbox.press("Space")
    assert checkbox.is_checked(), f"Keyboard did not select {label}."


def click_page(page: Page, title: str) -> None:
    page.get_by_role("link", name=title).click()
    heading = "Products and reviews" if title == "Products & reviews" else title
    page.get_by_role("heading", name=heading).wait_for(timeout=15000)


def wait_for_job(page: Page, refresh_button: str, states: tuple[str, ...]) -> str:
    for _ in range(60):
        body = page.locator("body").inner_text()
        found = next((state for state in states if state in body), None)
        if found:
            return found
        page.get_by_role("button", name=refresh_button).click()
        page.wait_for_timeout(1000)
    return "Pending"


def upload_document(page: Page, key: str, category: str, filename: str) -> None:
    category_field = page.get_by_label("Category", exact=True)
    if category_field.input_value() != category:
        category_field.click()
        page.get_by_role("option", name=category, exact=True).click()
    page.get_by_label("Logical document key").fill(key)
    page.locator('input[type="file"]').set_input_files(DEMO / filename)
    page.get_by_test_id("stFileChipName").wait_for(timeout=10000)
    page.wait_for_timeout(700)
    page.get_by_role("button", name="Upload document").click()
    page.get_by_text("Document version queued", exact=False).wait_for(timeout=30000)
    state = wait_for_job(
        page,
        "Refresh document status",
        ("Latest document job · Succeeded", "Latest document job · Failed"),
    )
    if "Failed" in state:
        raise RuntimeError(f"Document ingestion failed for {filename}.")
    page.get_by_label("Document version to approve or revoke").wait_for(timeout=60000)
    # New uploads sort first, so the default selected row is the just-processed version.
    page.get_by_role("button", name="Save approval").click()
    page.wait_for_timeout(1000)


def create_ticket(page: Page, message: str, external_id: str) -> None:
    page.get_by_role("tab", name="New ticket").click()
    page.get_by_label("Product").click()
    page.get_by_text("ReviewIQ Headphones", exact=False).click()
    page.get_by_label("Customer's original message").fill(message)
    page.get_by_label("Synthetic order reference (optional)").fill("DEMO-WARRANTY-1")
    page.get_by_label("External ticket ID (optional)").fill(external_id)
    page.get_by_role("button", name="Create ticket").click()
    page.get_by_text("Ticket created", exact=False).wait_for(timeout=30000)
    page.get_by_role("tab", name="Ticket history").click()
    page.get_by_role(
        "button", name="Classify ticket and retrieve policy context"
    ).click()
    page.get_by_role("button", name="Generate a grounded draft").wait_for(timeout=30000)
    page.get_by_role("button", name="Generate a grounded draft").click()
    page.get_by_role("heading", name="Ticket · Awaiting Approval").wait_for(
        timeout=135000
    )


def main() -> None:
    passwords = {
        "admin": os.environ["FRONTEND_E2E_ADMIN_PASSWORD"],
        "analyst": os.environ["FRONTEND_E2E_ANALYST_PASSWORD"],
        "support": os.environ["FRONTEND_E2E_SUPPORT_PASSWORD"],
    }
    browser_path = os.environ.get(
        "FRONTEND_E2E_BROWSER",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    )
    SCREENSHOTS.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=browser_path, headless=True
        )
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.goto(URL, wait_until="domcontentloaded")
        sign_in(page, "admin@demo.invalid", passwords["admin"])
        admin_nav = page.locator("body").inner_text()
        assert "Evaluation" in admin_nav and "Operations" in admin_nav
        page.get_by_role("button", name="Load metrics").click()
        page.get_by_text("Overview from SQL", exact=True).wait_for(timeout=30000)
        page.screenshot(path=SCREENSHOTS / "overview-desktop.png", full_page=True)

        click_page(page, "Products & reviews")
        page.get_by_role("tab", name="Catalog").click()
        for external_id, name in (
            ("headphones-a", "ReviewIQ Headphones"),
            ("speaker-b", "ReviewIQ Speaker"),
        ):
            if page.get_by_text(name, exact=True).count() == 0:
                field = page.get_by_label("External product ID")
                if not field.is_visible():
                    page.get_by_text("Add product", exact=True).click()
                    field.wait_for(state="visible", timeout=10000)
                field.fill(external_id)
                page.get_by_label("Product name").fill(name)
                page.get_by_role("button", name="Create product").click()
                page.get_by_text(name, exact=True).first.wait_for(
                    state="attached", timeout=15000
                )

        # A separate browser context checks role navigation and session separation.
        other = browser.new_context(viewport={"width": 1280, "height": 900})
        support_page = other.new_page()
        support_page.goto(URL, wait_until="domcontentloaded")
        sign_in(support_page, "support@demo.invalid", passwords["support"])
        support_nav = support_page.locator("body").inner_text()
        assert "Support tickets" in support_nav
        assert "Products & reviews" not in support_nav
        assert "Operations" not in support_nav
        support_page.get_by_role("button", name="Sign out").click()
        support_page.get_by_label("Email").wait_for(timeout=10000)
        other.close()

        sign_out(page)
        sign_in(page, "analyst@demo.invalid", passwords["analyst"])
        analyst_nav = page.locator("body").inner_text()
        assert "Customer intelligence" in analyst_nav
        assert "Support tickets" not in analyst_nav
        assert "Operations" not in analyst_nav
        click_page(page, "Products & reviews")
        page.get_by_role("tab", name="Upload reviews").click()
        page.get_by_label("Source system").fill("synthetic-demo")
        page.locator('input[type="file"]').set_input_files(DEMO / "reviews.csv")
        page.get_by_text("reviews.csv", exact=False).wait_for(timeout=10000)
        page.wait_for_timeout(1000)
        page.get_by_role("button", name="Upload and validate").click()
        page.get_by_text("Upload accepted.", exact=False).wait_for(timeout=30000)
        page.get_by_text("Accepted", exact=True).wait_for(timeout=30000)
        page.get_by_text("Duplicates", exact=True).wait_for(timeout=30000)
        page.get_by_text("Rejected", exact=True).wait_for(timeout=30000)
        page.get_by_text("Conflicts", exact=True).wait_for(timeout=30000)
        job_text = page.locator("body").inner_text()
        assert "Accepted" in job_text and "Duplicates" in job_text
        assert "Rejected" in job_text and "Conflicts" in job_text

        page.get_by_role("tab", name="Review records").click()
        page.get_by_label("Review text contains").fill("battery")
        page.get_by_role("button", name="Search reviews").click()
        page.get_by_text("Enrich a review", exact=True).wait_for(timeout=30000)
        page.get_by_role("button", name="Queue enrichment").click()
        page.get_by_text("Enrichment queued:", exact=False).wait_for(timeout=30000)
        enrichment_state = wait_for_job(
            page,
            "Refresh enrichment status",
            ("Latest enrichment: Succeeded", "Latest enrichment: Failed"),
        )
        print(f"Review import counters observed; enrichment: {enrichment_state}.")

        click_page(page, "Customer intelligence")
        page.get_by_label("Question").fill("Review counts")
        page.get_by_role("button", name="Ask ReviewIQ").click()
        page.get_by_text("Authoritative SQL results", exact=True).wait_for(
            timeout=30000
        )
        page.get_by_text("Total Reviews", exact=True).wait_for(timeout=30000)
        sql_text = page.locator("body").inner_text()
        page.screenshot(path=SCREENSHOTS / "intelligence-desktop.png", full_page=True)
        assert "Total Reviews" in sql_text and "10" in sql_text
        page.get_by_label("Question").fill("Why do customers mention battery problems?")
        page.get_by_label("Optional aspect key").fill("battery")
        page.get_by_role("button", name="Ask ReviewIQ").click()
        page.get_by_text(re.compile(r"Intent: retrieval"), exact=False).wait_for(
            timeout=90000
        )
        evidence_text = page.locator("body").inner_text()
        evidence_status = next(
            (line.strip() for line in evidence_text.splitlines() if "Intent:" in line),
            "No status label rendered",
        )
        print(f"Review retrieval: {evidence_status}.")
        page.set_viewport_size({"width": 390, "height": 844})
        page.screenshot(path=SCREENSHOTS / "intelligence-narrow.png", full_page=True)
        page.set_viewport_size({"width": 1440, "height": 1000})
        click_page(page, "Overview")
        page.get_by_role("button", name="Load metrics").click()
        page.get_by_text("Overview from SQL", exact=True).wait_for(timeout=30000)
        page.set_viewport_size({"width": 390, "height": 844})
        page.screenshot(path=SCREENSHOTS / "overview-narrow.png", full_page=True)

        page.set_viewport_size({"width": 1440, "height": 1000})
        sign_out(page)
        sign_in(page, "admin@demo.invalid", passwords["admin"])
        click_page(page, "Knowledge library")
        page.get_by_role("tab", name="Documents").click()
        upload_document(page, "demo-warranty-policy", "warranty", "warranty_policy.txt")
        upload_document(
            page,
            "demo-troubleshooting-guide",
            "troubleshooting",
            "troubleshooting.txt",
        )
        page.screenshot(path=SCREENSHOTS / "knowledge-documents.png", full_page=True)
        page.get_by_role("tab", name="Knowledge Q&A").click()
        page.get_by_label("Question").fill(
            "What details should a support agent check for a warranty request?"
        )
        page.get_by_role("button", name="Search approved knowledge").click()
        page.wait_for_function(
            '["Answer found in approved source material.", '
            + '"The approved sources do not support an answer to this question.", '
            + '"The knowledge service returned an unavailable status.", '
            + '"FastAPI returned ", "FastAPI could not be reached."].some('
            + "message => document.body.innerText.includes(message))",
            timeout=135000,
        )
        knowledge_result = page.locator("body").inner_text()
        assert "Answer found in approved source material." in knowledge_result, (
            "Knowledge Q&A did not return the expected grounded answer: "
            + knowledge_result[-1200:]
        )
        page.get_by_text("Retrieved evidence", exact=True).wait_for(timeout=15000)
        citation = page.get_by_text("warranty_policy.txt", exact=False).last
        citation.wait_for(timeout=15000)
        citation.click()
        page.get_by_text(
            "Warranty coverage requires a support agent to review the product and order details.",
            exact=False,
        ).wait_for(timeout=15000)
        page.screenshot(path=SCREENSHOTS / "knowledge-answer.png", full_page=True)
        page.get_by_label("Question").fill(
            "Which country is this product manufactured in?"
        )
        page.get_by_role("button", name="Search approved knowledge").click()
        page.get_by_text(
            "The approved sources do not support an answer to this question.",
            exact=True,
        ).wait_for(timeout=60000)

        sign_out(page)
        sign_in(page, "support@demo.invalid", passwords["support"])
        click_page(page, "Support tickets")
        create_ticket(
            page,
            "My headphones battery will not hold a charge. Please review warranty coverage.",
            f"p9-{RUN_ID}-approve",
        )
        page.get_by_label("Edit wording").wait_for(timeout=90000)
        exact_text = page.get_by_label("Edit wording").input_value()
        opening_choices = {
            "Thank you for letting us know.": "I understand your concern.",
            "I understand your concern.": "Thank you for letting us know.",
        }
        closing_choices = {
            "Could you share what you have already tried?": "Could you confirm the details for a support agent to review?",
            "Could you confirm the details for a support agent to review?": "Could you share what you have already tried?",
        }
        opening = next(
            (line for line in opening_choices if exact_text.startswith(line)), None
        )
        trimmed_text = exact_text.rstrip()
        closing = next(
            (line for line in closing_choices if trimmed_text.endswith(line)), None
        )
        assert opening is not None and closing is not None, (
            f"Draft framing did not match the API edit contract: {exact_text!r}"
        )
        trailing_whitespace = exact_text[len(trimmed_text) :]
        edited_text = (
            opening_choices[opening]
            + exact_text[len(opening) : len(trimmed_text) - len(closing)]
            + closing_choices[closing]
            + trailing_whitespace
        )
        page.get_by_label("Edit wording").fill(edited_text)
        check_with_keyboard(page, "Save this exact text as a new revision")
        page.get_by_role("button", name="Save edited revision").click()
        page.wait_for_function(
            "document.body.innerText.includes('Revision 2 · Awaiting Approval')",
            timeout=30000,
        )
        check_with_keyboard(page, "I reviewed and approve this exact text")
        page.get_by_role("button", name="Confirm approval").click()
        page.get_by_role("heading", name="Ticket · Approved").wait_for(timeout=30000)
        page.screenshot(path=SCREENSHOTS / "ticket-approved.png", full_page=True)

        create_ticket(
            page,
            "My headphones battery drains after a short call; is warranty support available?",
            f"p9-{RUN_ID}-reject",
        )
        page.get_by_label("Reason for rejection").fill(
            "Please include the approved troubleshooting steps before asking about warranty eligibility."
        )
        check_with_keyboard(
            page, "Reject this exact revision and preserve it in history"
        )
        page.get_by_role("button", name="Confirm rejection").click()
        page.get_by_role("heading", name="Ticket · Rejected").wait_for(timeout=30000)
        page.get_by_role("button", name="Generate a grounded draft").click()
        page.wait_for_function(
            "document.body.innerText.includes('Revision 2 · Awaiting Approval')",
            timeout=135000,
        )
        history_text = page.locator("body").inner_text()
        assert "Revision 1 · Rejected" in history_text
        assert "Ticket audit timeline" in history_text
        page.screenshot(
            path=SCREENSHOTS / "ticket-revision-history.png", full_page=True
        )

        sign_out(page)
        sign_in(page, "admin@demo.invalid", passwords["admin"])
        click_page(page, "Evaluation")
        check_with_keyboard(page, "Run the frozen regression suite")
        page.get_by_role("button", name="Submit evaluation").click()
        page.get_by_text("Evaluation queued", exact=False).wait_for(timeout=30000)
        wait_for_job(
            page,
            "Refresh evaluation runs",
            ("Succeeded", "Failed"),
        )
        page.screenshot(path=SCREENSHOTS / "evaluation-runs.png", full_page=True)
        click_page(page, "Operations")
        assert (
            "Global audit-event browsing is not available"
            in page.locator("body").inner_text()
        )
        page.screenshot(path=SCREENSHOTS / "operations.png", full_page=True)
        print("Chromium walkthrough reached Operations after both user journeys.")
        browser.close()


if __name__ == "__main__":
    main()
