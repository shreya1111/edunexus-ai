"""Synthetic inputs only. Network disabled unless the key is explicitly configured."""

import os
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from google import genai
from google.genai import errors

from demo import Demo
from fixtures import lines
from provider import Gemini, structurally_valid, valid

chunks = {"synthetic": lines[2]}


@pytest.fixture
def gateway(monkeypatch):
    mock = MagicMock()
    monkeypatch.setattr(genai, "Client", mock)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-local-test")
    return mock.return_value.__enter__.return_value.models


@pytest.mark.parametrize(
    "failure,expected",
    [
        (TimeoutError(), 504),
        (errors.APIError(429, {"error": {"message": "quota"}}), 429),
        (errors.APIError(400, {}), 502),
    ],
)
def test_no_fallback(gateway, failure, expected):
    gateway.generate_content.side_effect = failure
    with pytest.raises(HTTPException) as raised:
        Gemini().generate(chunks, 1, "Easy", [])
    assert raised.value.status_code == expected
    assert gateway.generate_content.call_count == 1


def test_empty_or_malformed(gateway):
    gateway.generate_content.return_value.text = '{"questions":[]}'
    assert not Gemini().generate(chunks, 1, "Easy", []).questions
    gateway.generate_content.return_value.text = (
        '{"questions":[{"stem":"Unsupported"}]}'
    )
    with pytest.raises(HTTPException) as raised:
        Gemini().generate(chunks, 1, "Easy", [])
    assert raised.value.status_code == 502


def test_second_review_filters(gateway):
    batch = Demo().generate(chunks, 2, "Easy", [])
    gateway.generate_content.side_effect = [
        SimpleNamespace(text=batch.model_dump_json()),
        SimpleNamespace(text='{"supported":[1]}'),
    ]
    result = Gemini().generate(chunks, 2, "Easy", [])
    assert result.questions == batch.questions[1:]
    for call in gateway.generate_content.call_args_list:
        config = call.kwargs["config"]
        assert not config.tools and config.automatic_function_calling.disable
        assert "fake-local-test" not in call.kwargs["contents"]
    gateway.get.assert_called_once()


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_TESTS") != "1" or not os.getenv("GEMINI_API_KEY"),
    reason="Live test requires opt-in and credentials",
)
def test_live_synthetic_lesson():
    result = Gemini().generate(chunks, 1, "Easy", [])
    assert result.questions and valid(result.questions[0], chunks)


def challenge():
    original, number = Demo().generate(chunks, 2, "Easy", []).questions
    twice = original.model_copy(
        update={
            "stem": "What fraction of the sampling rate gives twice the Nyquist frequency?"
        }
    )
    changed = number.model_copy(update={"stem": number.stem.replace("48", "96")})
    ambiguous = original.model_copy(deep=True)
    ambiguous.options[1].text = "50 percent"
    return [original, twice, changed, ambiguous]


def test_local_semantics():
    items = challenge()
    # All four survive lexical checks. Only one matches an approved fixture.
    assert all(structurally_valid(q, chunks) for q in items)
    assert [valid(q, chunks) for q in items] == [True, False, False, True]
    assert [Demo().verify(q) for q in items] == [True, False, False, False]


@pytest.mark.parametrize(
    "response",
    ["{}", '{"supported":[0,0]}', '{"supported":[1]}', '{"supported":[true]}'],
)
def test_malformed_verification(gateway, response):
    gateway.generate_content.return_value.text = response
    with pytest.raises(HTTPException) as err:
        Gemini().verify(challenge()[0])
    assert err.value.status_code == 502


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_TESTS") != "1" or not os.getenv("GEMINI_API_KEY"),
    reason="Opt-in live semantic challenge",
)
def test_live_semantic_challenge():
    from provider import connection, semantic_review

    with connection() as (client, model):
        accepted = semantic_review(client, model, challenge())
        print("Accepted indices", sorted(accepted))
        assert accepted == {0}


def test_busy_reviewer_retries_only_review(gateway, monkeypatch):
    wait = MagicMock()
    monkeypatch.setattr("provider.time.sleep", wait)
    batch = Demo().generate(chunks, 1, "Easy", [])
    gateway.generate_content.side_effect = [
        SimpleNamespace(text=batch.model_dump_json()),
        errors.APIError(503, {}),
        SimpleNamespace(text='{"supported":[0]}'),
    ]
    assert Gemini().generate(chunks, 1, "Easy", []).questions == batch.questions
    calls = gateway.generate_content.call_args_list
    assert (
        len(calls) == 3 and calls[1].kwargs["contents"] == calls[2].kwargs["contents"]
    )
    wait.assert_called_once_with(5)


def test_busy_generation_stops_after_one_retry(gateway, monkeypatch):
    monkeypatch.setattr("provider.time.sleep", lambda _: None)
    gateway.generate_content.side_effect = errors.APIError(503, {})
    with pytest.raises(HTTPException) as err:
        Gemini().generate(chunks, 1, "Easy", [])
    assert err.value.status_code == 503 and "generation" in err.value.detail
    assert gateway.generate_content.call_count == 2


def test_budget_counts_lookup_generation_retry_and_reviews(gateway, monkeypatch):
    monkeypatch.setattr("provider.time.sleep", lambda _: None)
    batch = Demo().generate(chunks, 1, "Easy", [])
    gateway.generate_content.side_effect = [
        errors.APIError(503, {}),
        SimpleNamespace(text=batch.model_dump_json()),
        SimpleNamespace(text='{"supported":[0]}'),
        SimpleNamespace(text='{"supported":[0]}'),
    ]
    charge = MagicMock()
    engine = Gemini(before_request=charge)
    assert engine.generate(chunks, 1, "Easy", []).questions
    assert engine.verify(batch.questions[0])
    assert charge.call_count == 5
    charge.side_effect = HTTPException(429, "Limit reached")
    with pytest.raises(HTTPException) as exc:
        engine.generate(chunks, 1, "Easy", [])
    assert exc.value.status_code == 429
    assert gateway.get.call_count == 1
    assert gateway.generate_content.call_count == 4
