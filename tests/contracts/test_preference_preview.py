"""Sparse explicit presence and inspectable exact defaults, without persistence or inference."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from research_assistant.contracts import FixedPaperRequest, ResearchRequest, canonical_json
from research_assistant.coordinate_contracts import CoordinateSubmission
from research_assistant.personal_contracts import (
    ExplicitChoices,
    ExplicitFilters,
    FullTextPreference,
    PersonalDraft,
    PreferenceRecord,
    PreferenceReference,
    PresentationPreference,
    PublicationDatesPreference,
    TopicPreference,
)
from research_assistant.preferences import PersonalError, compile_preview


def saved(value, index=1):
    now = datetime.now(UTC)
    return PreferenceRecord(
        preference_id=f"pref:{index}",
        owner_id="owner:1",
        version=1,
        created_at=now,
        updated_at=now,
        preference=value,
    )


def draft(records=(), **kwargs):
    return PersonalDraft(
        corpus_id="corpus:1",
        selected=tuple(
            PreferenceReference(preference_id=p.preference_id, version=p.version) for p in records
        ),
        **kwargs,
    )


def test_four_selected_defaults_compile_exact_native_values_and_origins():
    records = (
        saved(TopicPreference(value="Exact topic")),
        saved(PublicationDatesPreference(year_from=2010, year_to=2025), 2),
        saved(FullTextPreference(value=True), 3),
        saved(PresentationPreference(value="concise"), 4),
    )
    preview = compile_preview(draft(records), records)
    assert preview.request == ResearchRequest(
        question="Exact topic",
        corpus_id="corpus:1",
        filters=records[1].preference.model_dump(exclude={"kind"}) | {"full_text_only": True},
    )
    assert preview.presentation == "concise"
    assert len(preview.applied) == 5 and not preview.explicit
    assert {x.preference_id for x in preview.applied} == {x.preference_id for x in records}
    assert compile_preview(draft(records), records).preview_hash == preview.preview_hash


def test_explicit_null_false_topic_and_presentation_override_exact_leaves():
    records = (
        saved(TopicPreference(value="Saved topic")),
        saved(PublicationDatesPreference(year_from=2010, year_to=2025), 2),
        saved(FullTextPreference(value=True), 3),
        saved(PresentationPreference(value="concise"), 4),
    )
    request = draft(
        records,
        explicit=ExplicitChoices(
            question="Explicit topic",
            filters=ExplicitFilters(year_from=None, full_text_only=False),
            presentation="standard",
        ),
    )
    preview = compile_preview(request, records)
    assert preview.request.question == "Explicit topic"
    assert preview.request.filters.year_from is None and preview.request.filters.year_to == 2025
    assert preview.request.filters.full_text_only is False and preview.presentation == "standard"
    assert [(a.field, a.preference_id, a.value) for a in preview.applied] == [
        ("filters.year_to", "pref:2", 2025)
    ]
    assert {a.field: a.value for a in preview.explicit} == {
        "question": "Explicit topic",
        "filters.year_from": None,
        "filters.full_text_only": False,
        "presentation": "standard",
    }
    restored = PersonalDraft.model_validate_json(canonical_json(request))
    assert compile_preview(restored, records) == preview


def test_unselected_saved_values_are_not_automatically_applied():
    preview = compile_preview(draft(explicit=ExplicitChoices(question="Only explicit")), ())
    assert preview.request.filters.year_from is None and not preview.request.filters.full_text_only
    assert not preview.applied and preview.presentation == "standard"


@pytest.mark.parametrize(
    "mode,kind",
    [("fixed", ResearchRequest), ("single", ResearchRequest), ("coordinate", CoordinateSubmission)],
)
def test_preview_compiles_but_never_activates_modes(mode, kind):
    request = draft(mode=mode, explicit=ExplicitChoices(question="Exact topic"))
    preview = compile_preview(request, ())
    assert type(preview.request) is kind
    assert preview.request.mode == mode
    assert not hasattr(preview.request, "owner_id") and not hasattr(preview.request, "limits")


def test_fixed_selection_and_coordinate_worker_count_survive():
    fixed = compile_preview(
        draft(paper_ids=("paper:2", "paper:1"), explicit=ExplicitChoices(question="Compare")), ()
    )
    assert isinstance(fixed.request, FixedPaperRequest)
    assert fixed.request.paper_ids == ("paper:2", "paper:1")
    coordinate = compile_preview(
        draft(mode="coordinate", worker_count=3, explicit=ExplicitChoices(question="Compare")), ()
    )
    assert coordinate.request.worker_count == 3


def test_duplicate_targeting_missing_topic_and_reversed_merged_dates_are_rejected():
    one, two = saved(TopicPreference(value="First")), saved(TopicPreference(value="Second"), 2)
    with pytest.raises(PersonalError, match="personal_ambiguous_preference"):
        compile_preview(draft((one, two)), (one, two))
    with pytest.raises(PersonalError, match="personal_question_required"):
        compile_preview(draft(), ())
    dates = saved(PublicationDatesPreference(year_to=2010))
    with pytest.raises(PersonalError, match="personal_invalid_request"):
        compile_preview(
            draft(
                (dates,),
                explicit=ExplicitChoices(
                    question="Compare", filters=ExplicitFilters(year_from=2020)
                ),
            ),
            (dates,),
        )


def test_record_reference_mismatch_cannot_silently_compile_new_defaults():
    record = saved(TopicPreference(value="First"))
    request = draft((record,))
    for records in (
        (),
        (record.model_copy(update={"version": 2}),),
        (saved(TopicPreference(value="Other"), 2),),
    ):
        with pytest.raises(PersonalError, match="personal_stale"):
            compile_preview(request, records)


def test_even_fully_overridden_selection_versions_bind_preview_hash():
    record = saved(TopicPreference(value="First"))
    explicit = ExplicitChoices(question="Always explicit")
    a = compile_preview(draft((record,), explicit=explicit), (record,))
    newer = record.model_copy(update={"version": 2})
    b = compile_preview(draft((newer,), explicit=explicit), (newer,))
    assert a.request == b.request and a.applied == b.applied == ()
    assert a.preview_hash != b.preview_hash


def test_presentation_null_is_not_a_silent_fallback():
    with pytest.raises(ValidationError):
        ExplicitChoices(presentation=None)
