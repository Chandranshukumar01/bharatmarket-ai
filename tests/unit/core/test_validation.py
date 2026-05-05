from apps.backend.models.campaign.nodes.validator import (
    cultural_validator,
    should_regenerate,
)


def test_cultural_validator_score():
    state = {
        "campaign_draft": {"whatsapp_text": "Buy now!"},
        "cultural_context": {"tone": "polite"},
        "iteration_count": 1,
    }

    import unittest.mock as mock

    with mock.patch(
        "backend.models.campaign.nodes.validator.evaluate_cultural_safety"
    ) as mock_eval:
        mock_eval.return_value = {"score": 0.9, "issues": []}

        result = cultural_validator(state)
        assert result["validation_result"]["score"] == 0.9


def test_should_regenerate_logic():
    # Scenario: Low score, below max iterations
    state = {"validation_result": {"score": 0.5}, "iteration_count": 1}
    assert should_regenerate(state) == "campaign_generator"

    # Scenario: High score
    state = {"validation_result": {"score": 0.9}, "iteration_count": 1}
    assert should_regenerate(state) == "finalizer"

    # Scenario: Max iterations reached
    state = {"validation_result": {"score": 0.5}, "iteration_count": 3}
    assert should_regenerate(state) == "finalizer"
