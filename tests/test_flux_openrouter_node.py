#!/usr/bin/env python

import base64
import io
import json

import numpy as np
import pytest
import requests
from PIL import Image

from src.flux_openrouter_node import openrouter
from src.flux_openrouter_node.nodes import (
    ASPECT_RATIOS,
    MODEL_CONFIG,
    NODE_CLASS_MAPPINGS,
    NODE_DISPLAY_NAME_MAPPINGS,
    OUTPUT_FORMATS,
    FluxOpenRouterGenerate,
    FluxOpenRouterReadEnv,
)
from src.flux_openrouter_node.openrouter import OpenRouterError, post_image_request, response_to_tensor


class MockResponse:
    def __init__(self, status_code=200, body=b"{}", headers=None):
        self.status_code = status_code
        self.body = body
        self.headers = headers or {}
        self.closed = False

    def iter_content(self, chunk_size):
        for offset in range(0, len(self.body), chunk_size):
            yield self.body[offset : offset + chunk_size]

    def close(self):
        self.closed = True


def image_result(mode="RGB", size=(3, 2), media_type="image/png"):
    color = 127 if mode == "L" else ((127, 64, 255, 128) if mode == "RGBA" else (127, 64, 255))
    image = Image.new(mode, size, color)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return {
        "data": [
            {
                "b64_json": base64.b64encode(buffer.getvalue()).decode("ascii"),
                "media_type": media_type,
            }
        ]
    }


def encoded_response(result):
    return MockResponse(body=json.dumps(result).encode("utf-8"))


def valid_generate_args():
    return {
        "prompt": "A fennec fox astronaut",
        "model": "black-forest-labs/flux.2-pro",
        "aspect_ratio": "16:9",
        "output_format": "png",
        "seed": 42,
        "steps": 30,
        "guidance": 3.0,
        "safety_tolerance": 2,
    }


def test_registration_and_metadata():
    assert NODE_CLASS_MAPPINGS == {
        "FluxOpenRouterGenerate": FluxOpenRouterGenerate,
        "FluxOpenRouterReadEnv": FluxOpenRouterReadEnv,
    }
    assert NODE_DISPLAY_NAME_MAPPINGS == {
        "FluxOpenRouterGenerate": "FLUX.2 via OpenRouter",
        "FluxOpenRouterReadEnv": "Read Environment Variable",
    }
    assert FluxOpenRouterGenerate.RETURN_TYPES == ("IMAGE",)
    assert FluxOpenRouterGenerate.RETURN_NAMES == ("image",)
    assert FluxOpenRouterGenerate.FUNCTION == "generate"
    assert FluxOpenRouterGenerate.CATEGORY == "OpenRouter/image"
    assert FluxOpenRouterReadEnv.RETURN_TYPES == ("STRING",)
    assert FluxOpenRouterReadEnv.RETURN_NAMES == ("value",)
    assert FluxOpenRouterReadEnv.FUNCTION == "read"
    assert FluxOpenRouterReadEnv.CATEGORY == "OpenRouter/config"


def test_schema_lists_every_openrouter_bfl_model_without_transport(monkeypatch):
    calls = []
    monkeypatch.setattr(openrouter.requests, "post", lambda *args, **kwargs: calls.append((args, kwargs)))

    schema = FluxOpenRouterGenerate.INPUT_TYPES()

    assert schema["required"]["model"][0] == tuple(MODEL_CONFIG)
    assert schema["required"]["aspect_ratio"][0] == ASPECT_RATIOS
    assert schema["required"]["output_format"][0] == OUTPUT_FORMATS
    assert "prompt" not in schema["required"]
    assert schema["optional"]["prompt"][0] == "STRING"
    assert schema["optional"]["prompt"][1]["multiline"] is True
    assert schema["optional"]["prompt"][1]["default"] == ""
    assert schema["optional"]["prompt_input"][0] == "STRING"
    assert schema["optional"]["prompt_input"][1]["forceInput"] is True
    assert schema["optional"]["api_key"][0] == "STRING"
    assert schema["optional"]["api_key"][1]["forceInput"] is True
    assert tuple(schema["optional"]) == (
        "prompt",
        "prompt_input",
        "api_key",
        "image_1",
        "image_2",
        "image_3",
        "image_4",
        "image_5",
        "image_6",
        "image_7",
        "image_8",
    )
    assert all(schema["optional"][f"image_{index}"][0] == "IMAGE" for index in range(1, 9))
    assert calls == []


def test_environment_reader_defaults_to_openrouter_key():
    schema = FluxOpenRouterReadEnv.INPUT_TYPES()

    assert schema["required"]["variable_name"][1]["default"] == "OPENROUTER_API_KEY"


def test_environment_reader_returns_value_and_hashes_cache_key(monkeypatch):
    monkeypatch.setenv("CUSTOM_TEXT_SETTING", "first-secret")

    assert FluxOpenRouterReadEnv().read("CUSTOM_TEXT_SETTING") == ("first-secret",)
    first = FluxOpenRouterReadEnv.IS_CHANGED("CUSTOM_TEXT_SETTING")
    monkeypatch.setenv("CUSTOM_TEXT_SETTING", "second-secret")
    second = FluxOpenRouterReadEnv.IS_CHANGED("CUSTOM_TEXT_SETTING")

    assert first != second
    assert "secret" not in first
    assert len(first) == 64


def test_environment_reader_rejects_missing_or_invalid_name(monkeypatch):
    monkeypatch.delenv("MISSING_SETTING", raising=False)

    with pytest.raises(OpenRouterError, match="MISSING_SETTING"):
        FluxOpenRouterReadEnv().read("MISSING_SETTING")
    with pytest.raises(OpenRouterError, match="invalid"):
        FluxOpenRouterReadEnv().read("BAD=NAME")


def test_missing_key_fails_before_transport(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    calls = []
    monkeypatch.setattr(openrouter.requests, "post", lambda *args, **kwargs: calls.append((args, kwargs)))

    with pytest.raises(OpenRouterError, match="api_key or set OPENROUTER_API_KEY"):
        FluxOpenRouterGenerate().generate(**valid_generate_args())

    assert calls == []


def test_connected_api_key_overrides_environment(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "environment-key")
    captured = {}

    def post(url, **kwargs):
        captured.update(kwargs)
        return encoded_response(image_result())

    monkeypatch.setattr(openrouter.requests, "post", post)

    FluxOpenRouterGenerate().generate(**valid_generate_args(), api_key=" connected-key ")

    assert captured["headers"]["Authorization"] == "Bearer connected-key"


def test_generate_posts_exact_openrouter_payload(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    captured = {}

    def post(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return encoded_response(image_result())

    monkeypatch.setattr(openrouter.requests, "post", post)

    (image,) = FluxOpenRouterGenerate().generate(**valid_generate_args())

    assert captured["url"] == "https://openrouter.ai/api/v1/images"
    assert captured["headers"] == {"Authorization": "Bearer secret-key", "Content-Type": "application/json"}
    assert captured["stream"] is True
    assert captured["timeout"] == (10, 300)
    assert captured["json"] == {
        "model": "black-forest-labs/flux.2-pro",
        "prompt": "A fennec fox astronaut",
        "aspect_ratio": "16:9",
        "output_format": "png",
        "n": 1,
        "seed": 42,
        "provider": {
            "options": {
                "black-forest-labs": {
                    "steps": 30,
                    "guidance": 3.0,
                    "safety_tolerance": 2,
                }
            }
        },
    }
    assert image.shape == (1, 2, 3, 3)
    assert image.dtype == np.float32
    assert 0.0 <= float(image.min()) <= float(image.max()) <= 1.0


def test_connected_prompt_input_overrides_text_widget(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    captured = {}

    def post(url, **kwargs):
        captured.update(kwargs)
        return encoded_response(image_result())

    monkeypatch.setattr(openrouter.requests, "post", post)

    FluxOpenRouterGenerate().generate(**valid_generate_args(), prompt_input=" Prompt from another node ")

    assert captured["json"]["prompt"] == "Prompt from another node"


@pytest.mark.parametrize(
    ("model", "provider_slug"),
    [
        ("black-forest-labs/flux.2-klein-4b", "black-forest-labs"),
        ("black-forest-labs/flux.2-max", "black-forest-labs/us-3"),
        ("black-forest-labs/flux.2-flex", "black-forest-labs/us-3"),
        ("black-forest-labs/flux.2-pro", "black-forest-labs"),
    ],
)
def test_every_model_uses_its_live_endpoint_provider_slug(monkeypatch, model, provider_slug):
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    captured = {}

    def post(url, **kwargs):
        captured.update(kwargs)
        return encoded_response(image_result())

    monkeypatch.setattr(openrouter.requests, "post", post)
    args = valid_generate_args()
    args["model"] = model

    FluxOpenRouterGenerate().generate(**args)

    assert captured["json"]["model"] == model
    assert tuple(captured["json"]["provider"]["options"]) == (provider_slug,)


def test_prompt_can_be_omitted_when_a_reference_is_connected(monkeypatch, array_tensor):
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    captured = {}

    def post(url, **kwargs):
        captured.update(kwargs)
        return encoded_response(image_result())

    monkeypatch.setattr(openrouter.requests, "post", post)
    reference = array_tensor(np.zeros((1, 2, 3, 3), dtype=np.float32))
    args = valid_generate_args()
    del args["prompt"]

    FluxOpenRouterGenerate().generate(**args, image_1=reference)

    assert "prompt" not in captured["json"]
    assert len(captured["json"]["input_references"]) == 1


def test_prompt_is_required_without_a_reference(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    calls = []
    monkeypatch.setattr(openrouter.requests, "post", lambda *args, **kwargs: calls.append((args, kwargs)))
    args = valid_generate_args()
    args["prompt"] = "   "

    with pytest.raises(OpenRouterError, match="required when no reference image"):
        FluxOpenRouterGenerate().generate(**args)

    assert calls == []


def test_separate_reference_connections_preserve_order_and_dimensions(monkeypatch, array_tensor):
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    captured = {}

    def post(url, **kwargs):
        captured.update(kwargs)
        return encoded_response(image_result())

    monkeypatch.setattr(openrouter.requests, "post", post)
    style = array_tensor(np.zeros((1, 2, 3, 3), dtype=np.float32))
    pose = array_tensor(np.ones((1, 4, 2, 3), dtype=np.float32))

    FluxOpenRouterGenerate().generate(**valid_generate_args(), image_1=style, image_2=pose)

    decoded = []
    for reference in captured["json"]["input_references"]:
        encoded = reference["image_url"]["url"].split(",", 1)[1]
        with Image.open(io.BytesIO(base64.b64decode(encoded))) as image:
            decoded.append((image.size, image.getpixel((0, 0))))
    assert decoded == [((3, 2), (0, 0, 0)), ((2, 4), (255, 255, 255))]


def test_numbered_reference_connections_reject_gaps(monkeypatch, array_tensor):
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    calls = []
    monkeypatch.setattr(openrouter.requests, "post", lambda *args, **kwargs: calls.append((args, kwargs)))
    reference = array_tensor(np.zeros((1, 2, 2, 3), dtype=np.float32))

    with pytest.raises(OpenRouterError, match="start at image_1 and have no gaps"):
        FluxOpenRouterGenerate().generate(**valid_generate_args(), image_2=reference)

    assert calls == []


def test_numbered_reference_connections_reject_image_batches(monkeypatch, array_tensor):
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    calls = []
    monkeypatch.setattr(openrouter.requests, "post", lambda *args, **kwargs: calls.append((args, kwargs)))
    batch = array_tensor(np.zeros((2, 2, 2, 3), dtype=np.float32))

    with pytest.raises(OpenRouterError, match="image_1 must contain exactly one image"):
        FluxOpenRouterGenerate().generate(**valid_generate_args(), image_1=batch)

    assert calls == []


def test_klein_rejects_more_than_four_numbered_connections_before_transport(monkeypatch, array_tensor):
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    calls = []
    monkeypatch.setattr(openrouter.requests, "post", lambda *args, **kwargs: calls.append((args, kwargs)))
    args = valid_generate_args()
    args["model"] = "black-forest-labs/flux.2-klein-4b"
    references = [array_tensor(np.zeros((1, 2 + index, 3 + index, 3), dtype=np.float32)) for index in range(5)]

    with pytest.raises(OpenRouterError, match="at most 4"):
        FluxOpenRouterGenerate().generate(
            **args,
            image_1=references[0],
            image_2=references[1],
            image_3=references[2],
            image_4=references[3],
            image_5=references[4],
        )

    assert calls == []


def test_provider_defaults_are_omitted(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "secret-key")
    captured = {}

    def post(url, **kwargs):
        captured.update(kwargs)
        return encoded_response(image_result())

    monkeypatch.setattr(openrouter.requests, "post", post)
    args = valid_generate_args()
    args["steps"] = 0
    args["guidance"] = 0

    FluxOpenRouterGenerate().generate(**args)

    options = captured["json"]["provider"]["options"]["black-forest-labs"]
    assert options == {"safety_tolerance": 2}


@pytest.mark.parametrize("mode", ["RGB", "RGBA", "L"])
def test_raster_modes_become_rgb_float32_bhwc(mode):
    tensor = response_to_tensor(image_result(mode=mode))

    assert tensor.shape == (1, 2, 3, 3)
    assert tensor.dtype == np.float32
    assert 0.0 <= float(tensor.min()) <= float(tensor.max()) <= 1.0


@pytest.mark.parametrize(
    ("result", "message"),
    [
        ({"data": []}, "no generated image"),
        ({"data": [{"b64_json": "%%%", "media_type": "image/png"}]}, "malformed base64"),
        ({"data": [{"b64_json": base64.b64encode(b"not-an-image").decode(), "media_type": "image/png"}]}, "invalid raster"),
        ({"data": [{"b64_json": "PHN2Zz48L3N2Zz4=", "media_type": "image/svg+xml"}]}, "unsupported image media type"),
        ({"data": [{"b64_json": "AA=="}]}, "unsupported image media type"),
    ],
)
def test_invalid_image_responses_are_rejected(result, message):
    with pytest.raises(OpenRouterError, match=message):
        response_to_tensor(result)


@pytest.mark.parametrize(
    ("status", "message"),
    [
        (400, "invalid image generation request"),
        (401, "invalid or disabled API key"),
        (402, "insufficient OpenRouter credits"),
        (403, "moderation"),
        (408, "timed out"),
        (429, "rate limit"),
        (502, "model provider failed"),
        (503, "no eligible model provider"),
    ],
)
def test_http_statuses_are_actionable_and_do_not_expose_body(monkeypatch, status, message):
    secret_body = b'{"error":{"message":"secret-key and private prompt"}}'
    monkeypatch.setattr(openrouter.requests, "post", lambda *args, **kwargs: MockResponse(status, secret_body))

    with pytest.raises(OpenRouterError, match=message) as caught:
        post_image_request("secret-key", {"prompt": "private prompt"})

    assert "secret-key" not in str(caught.value)
    assert "private prompt" not in str(caught.value)


def test_retry_after_is_surfaced_without_response_body(monkeypatch):
    response = MockResponse(429, b"private", {"Retry-After": "30"})
    monkeypatch.setattr(openrouter.requests, "post", lambda *args, **kwargs: response)

    with pytest.raises(OpenRouterError, match="Retry after: 30"):
        post_image_request("secret-key", {})

    assert response.closed is True


def test_non_json_success_is_rejected(monkeypatch):
    monkeypatch.setattr(openrouter.requests, "post", lambda *args, **kwargs: MockResponse(body=b"not json"))

    with pytest.raises(OpenRouterError, match="non-JSON"):
        post_image_request("secret-key", {})


def test_timeout_is_not_retried_and_does_not_leak_exception(monkeypatch):
    calls = 0

    def post(*args, **kwargs):
        nonlocal calls
        calls += 1
        raise requests.ReadTimeout("secret-key private prompt")

    monkeypatch.setattr(openrouter.requests, "post", post)

    with pytest.raises(OpenRouterError, match="may have been accepted") as caught:
        post_image_request("secret-key", {"prompt": "private prompt"})

    assert calls == 1
    assert "secret-key" not in str(caught.value)
    assert "private prompt" not in str(caught.value)
    assert caught.value.__cause__ is None


@pytest.mark.parametrize(
    "field,value,message",
    [
        ("prompt", None, "must be text"),
        ("prompt_input", 3, "must be text"),
        ("model", "other/model", "Unsupported"),
        ("aspect_ratio", "5:4", "aspect ratio"),
        ("output_format", "webp", "output format"),
        ("steps", 51, "Steps"),
        ("guidance", 1.0, "Guidance"),
        ("safety_tolerance", 6, "Safety tolerance"),
    ],
)
def test_runtime_validation(field, value, message):
    args = valid_generate_args()
    args[field] = value

    with pytest.raises(OpenRouterError, match=message):
        FluxOpenRouterGenerate().generate(**args)
