"""Role-aware page map; API authorization remains the security boundary."""

from collections.abc import Callable

import streamlit as st

from frontend.pages import (
    evaluations,
    intelligence,
    knowledge,
    operations,
    overview,
    reviews,
    tickets,
)

PageSpec = tuple[str, str, str, Callable[[], None]]
PAGE_SPECS: dict[str, tuple[PageSpec, ...]] = {
    "admin": (
        ("Overview", "📊", "overview", overview.render),
        ("Products & reviews", "📦", "products-reviews", reviews.render),
        (
            "Customer intelligence",
            "🔎",
            "customer-intelligence",
            intelligence.render,
        ),
        ("Knowledge library", "📚", "knowledge-library", knowledge.render),
        ("Support tickets", "🎫", "support-tickets", tickets.render),
        ("Evaluation", "🧪", "evaluation", evaluations.render),
        ("Operations", "⚙️", "operations", operations.render),
    ),
    "analyst": (
        ("Overview", "📊", "overview", overview.render),
        ("Products & reviews", "📦", "products-reviews", reviews.render),
        (
            "Customer intelligence",
            "🔎",
            "customer-intelligence",
            intelligence.render,
        ),
        ("Knowledge library", "📚", "knowledge-library", knowledge.render),
    ),
    "support": (
        ("Support tickets", "🎫", "support-tickets", tickets.render),
        ("Knowledge library", "📚", "knowledge-library", knowledge.render),
    ),
}


def page_titles_for_role(role: str) -> tuple[str, ...]:
    return tuple(title for title, _, _, _ in PAGE_SPECS.get(role, ()))


def pages_for_role(role: str) -> list[st.Page]:
    return [
        st.Page(render, title=title, icon=icon, url_path=path, default=index == 0)
        for index, (title, icon, path, render) in enumerate(PAGE_SPECS.get(role, ()))
    ]
