import json
from unittest.mock import MagicMock, patch

import pytest

from app.intelligence import MODEL_NAME, PROMPT, explain
from app.knowledge import validate_answer


@pytest.mark.parametrize(
    "answer,citations", [("Supported text", []), ("", ["review:a"]), ("text", ["review:a"])]
)
def test_contradictory_abstention_rejected(answer, citations):
    with pytest.raises(ValueError, match="contradictory_abstention"):
        validate_answer(
            dict(status="insufficient_evidence", answer=answer, citations=citations), []
        )


def test_legitimate_abstention_preserved():
    assert validate_answer(
        dict(status="insufficient_evidence", answer="", citations=[]), []
    ) == dict(status="insufficient_evidence", answer="", citations=[])


@pytest.mark.parametrize(
    "selection", ["Battery drains quickly.", "", "Battery lasts all day.", "There are 999 reviews"]
)
def test_grounded_provider_boundary(selection):
    hit = dict(citation_id="review:a", excerpt="Battery drains quickly.")
    evidence = [dict(hit=hit, label="negative", quote=hit["excerpt"])]
    provider = MagicMock()
    provider.__enter__.return_value.read.return_value = json.dumps(
        dict(done=True, message=dict(content=json.dumps(dict(negative=selection))))
    ).encode()
    with patch("app.intelligence.urlopen", return_value=provider) as call:
        if selection and selection != hit["excerpt"]:
            with pytest.raises(ValueError, match="unsupported_excerpt"):
                explain("Why?", "battery", evidence)
        else:
            result = explain("Why?", "battery", evidence)
            assert result["citations"] == ([hit] if selection else [])
            assert result["status"] == ("answered" if selection else "insufficient_evidence")
    sent = json.loads(call.call_args.args[0].data)
    assert sent["model"] == MODEL_NAME == "qwen2.5:3b"
    assert sent["messages"][0]["content"] == PROMPT
    assert sent["format"]["properties"]["negative"]["enum"] == ["", hit["excerpt"]]
    assert hit["citation_id"] not in json.dumps(sent)


def test_aspect_scope_and_uncertainty():
    from app.review_evidence import prepare

    hit = dict(
        source_id="a",
        citation_id="review:a",
        product_id="p",
        result_version=2,
        pipeline_version="v",
        excerpt="Battery dies. Sound is great.",
    )
    db = MagicMock()
    battery = dict(
        aspect_key="battery",
        sentiment="negative",
        polarity="negative",
        resolved_label="positive",
        evidence_text="Battery dies.",
    )
    sound = dict(battery, aspect_key="sound", evidence_text="Sound is great.")
    rows = db.execute.return_value.mappings.return_value
    for polarity, label in [("negative", "negative"), ("positive", "unresolved")]:
        rows.all.return_value = [dict(battery, polarity=polarity), sound]
        assert prepare(db, [hit], "battery") == [dict(hit=hit, label=label, quote="Battery dies.")]
    rows.all.return_value = [dict(battery, evidence_text=None), sound]
    assert prepare(db, [hit], "battery") == []
    assert prepare(db, [hit], "comfort") == []


def test_unknown_citation_still_rejected():
    with pytest.raises(ValueError, match="invalid_answer"):
        validate_answer(
            dict(status="answered", answer="Text", citations=["review:unknown"]),
            [dict(citation_id="review:a")],
        )
