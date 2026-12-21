"""Synthetic inputs only. Network disabled unless the key is explicitly configured."""

import os
from types import SimpleNamespace
from unittest.mock import MagicMock
from google import genai
from google.genai import errors
from fastapi import HTTPException
import pytest
from demo import Demo
from provider import Gemini, valid
from fixtures import lines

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


@pytest.mark.skipif(not os.getenv("GEMINI_API_KEY"), reason="No Gemini key configured")
def test_live_synthetic_lesson():
    result = Gemini().generate(chunks, 1, "Easy", [])
    assert result.questions and valid(result.questions[0], chunks)
