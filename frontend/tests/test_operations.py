from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

from streamlit.testing.v1 import AppTest

from frontend.pages import operations


def test_audit_filters_apply_explicitly_and_reset_pagination(monkeypatch):
    requests = []

    def get(path, schema, params=None):
        if path == "/api/v1/audit/events":
            requests.append(params)
            return SimpleNamespace(
                items=[], next_cursor="second" if not params["cursor"] else None
            )
        return None

    api = Mock(get=get)
    api.raw_get.return_value = None
    monkeypatch.setattr(operations, "client", lambda: nullcontext(api))
    app = AppTest.from_string(
        "from frontend.pages.operations import render\nrender()"
    ).run()
    app.text_input[0].set_value("  review_index.succeeded  ").run()
    assert requests[-1] == {"limit": 50, "cursor": None}

    app.text_input[0].set_value("  review_index.succeeded  ")
    app.button[0].click().run()
    assert not app.exception
    applied = {
        "action": "review_index.succeeded",
        "entity_type": None,
        "entity_id": None,
        "limit": 50,
        "cursor": None,
    }
    assert requests[-1] == applied
    app.button(key="audit_events_next").click().run()
    assert requests[-1] == {**applied, "cursor": "second"}
    app.button(key="audit_events_previous").click().run()
    assert requests[-1] == applied
    app.button(key="audit_events_next").click().run()
    app.text_input[0].set_value("")
    app.button[0].click().run()
    assert not app.exception
    assert requests[-1] == {**applied, "action": None}
