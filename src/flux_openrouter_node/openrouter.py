from __future__ import annotations

import base64
import binascii
import io
import json
from typing import Any

import numpy as np
import requests
import torch  # type: ignore[import-not-found]
from PIL import Image, ImageOps, UnidentifiedImageError

IMAGE_ENDPOINT = "https://openrouter.ai/api/v1/images"
CONNECT_TIMEOUT_SECONDS = 10
READ_TIMEOUT_SECONDS = 300
MAX_RESPONSE_BYTES = 64 * 1024 * 1024
MAX_IMAGE_BYTES = 32 * 1024 * 1024
MAX_IMAGE_PIXELS = 64_000_000

_STATUS_MESSAGES = {
    400: "invalid image generation request",
    401: "invalid or disabled API key",
    402: "insufficient OpenRouter credits or spending limit reached",
    403: "permission, moderation, or guardrail rejection",
    408: "OpenRouter timed out while processing the request",
    413: "request payload is too large",
    429: "OpenRouter rate limit reached",
    502: "model provider failed or returned an invalid response",
    503: "no eligible model provider is currently available",
    524: "OpenRouter infrastructure timed out",
    529: "model provider is overloaded",
}


class OpenRouterError(RuntimeError):
    pass


def tensor_inputs_to_references(image_inputs: list[Any], max_references: int) -> list[dict[str, Any]]:
    count = 0
    for images in image_inputs:
        if not hasattr(images, "shape") or len(images.shape) != 4:
            raise OpenRouterError("Input references must be ComfyUI IMAGE values in BHWC layout.")
        batch_size = int(images.shape[0])
        if batch_size < 1:
            raise OpenRouterError("An input reference batch is empty.")
        count += batch_size

    if count > max_references:
        raise OpenRouterError(f"This model accepts at most {max_references} reference images; received {count}.")

    references = []
    reference_index = 0
    for images in image_inputs:
        for batch_index in range(int(images.shape[0])):
            reference_index += 1
            array = images[batch_index].detach().cpu().numpy()
            if array.ndim != 3 or array.shape[2] not in (3, 4):
                raise OpenRouterError(f"Reference image {reference_index} must have three or four channels.")
            array = np.clip(array, 0.0, 1.0)
            array = np.rint(array * 255.0).astype(np.uint8)
            if array.shape[0] * array.shape[1] > MAX_IMAGE_PIXELS:
                raise OpenRouterError(f"Reference image {reference_index} has unexpectedly large dimensions.")
            image = Image.fromarray(array)
            buffer = io.BytesIO()
            image.save(buffer, format="PNG")
            image_bytes = buffer.getvalue()
            if len(image_bytes) > MAX_IMAGE_BYTES:
                raise OpenRouterError(f"Reference image {reference_index} is unexpectedly large.")
            encoded = base64.b64encode(image_bytes).decode("ascii")
            references.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{encoded}"},
                }
            )
    return references


def post_image_request(api_key: str, payload: dict[str, Any]) -> dict[str, Any]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    response = None
    try:
        response = requests.post(
            IMAGE_ENDPOINT,
            headers=headers,
            json=payload,
            stream=True,
            timeout=(CONNECT_TIMEOUT_SECONDS, READ_TIMEOUT_SECONDS),
        )
        if response.status_code != 200:
            raise _http_error(response.status_code, response.headers.get("Retry-After"))

        content_length = response.headers.get("Content-Length")
        if content_length and content_length.isdigit() and int(content_length) > MAX_RESPONSE_BYTES:
            raise OpenRouterError("OpenRouter returned an unexpectedly large response.")

        chunks = []
        total = 0
        for chunk in response.iter_content(chunk_size=64 * 1024):
            total += len(chunk)
            if total > MAX_RESPONSE_BYTES:
                raise OpenRouterError("OpenRouter returned an unexpectedly large response.")
            chunks.append(chunk)
        body = b"".join(chunks)
    except OpenRouterError:
        raise
    except requests.ConnectTimeout:
        raise OpenRouterError("Could not connect to OpenRouter before the request timeout; the request was not retried.") from None
    except requests.ReadTimeout:
        raise OpenRouterError(
            "OpenRouter did not respond before the read timeout. The paid request may have been accepted; it was not retried."
        ) from None
    except requests.RequestException:
        if response is not None:
            raise OpenRouterError(
                "The OpenRouter response was interrupted. The paid request may have been accepted; it was not retried."
            ) from None
        raise OpenRouterError("The OpenRouter request failed and was not retried.") from None
    finally:
        if response is not None:
            response.close()

    try:
        result = json.loads(body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise OpenRouterError("OpenRouter returned a non-JSON response.") from None
    if not isinstance(result, dict):
        raise OpenRouterError("OpenRouter returned an invalid JSON response.")
    return result


def response_to_tensor(result: dict[str, Any]) -> Any:
    data = result.get("data")
    if not isinstance(data, list) or not data:
        raise OpenRouterError("OpenRouter returned no generated image.")
    if len(data) != 1 or not isinstance(data[0], dict):
        raise OpenRouterError("OpenRouter returned an unexpected number of generated images.")

    encoded = data[0].get("b64_json")
    media_type = data[0].get("media_type")
    if not isinstance(encoded, str) or not encoded:
        raise OpenRouterError("OpenRouter returned an image without base64 data.")
    if media_type not in ("image/png", "image/jpeg"):
        raise OpenRouterError(f"OpenRouter returned unsupported image media type: {_safe_media_type(media_type)}.")
    if len(encoded) > (MAX_IMAGE_BYTES * 4 // 3) + 4:
        raise OpenRouterError("OpenRouter returned an unexpectedly large image.")

    try:
        image_bytes = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise OpenRouterError("OpenRouter returned malformed base64 image data.") from None
    if not image_bytes or len(image_bytes) > MAX_IMAGE_BYTES:
        raise OpenRouterError("OpenRouter returned an unexpectedly large image.")

    try:
        with Image.open(io.BytesIO(image_bytes)) as image:
            image.load()
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise OpenRouterError("OpenRouter returned an image with unexpectedly large dimensions.")
            converted = ImageOps.exif_transpose(image).convert("RGB")
            array = np.asarray(converted, dtype=np.float32).copy() / 255.0
    except OpenRouterError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise OpenRouterError("OpenRouter returned invalid raster image data.") from None

    return torch.from_numpy(array).unsqueeze(0)


def _http_error(status_code: int, retry_after: str | None) -> OpenRouterError:
    message = _STATUS_MESSAGES.get(status_code, "unexpected API error")
    suffix = ""
    if retry_after:
        retry_after = retry_after.replace("\r", " ").replace("\n", " ")[:80]
        suffix = f" Retry after: {retry_after}."
    return OpenRouterError(f"OpenRouter request failed ({status_code}): {message}.{suffix}")


def _safe_media_type(value: Any) -> str:
    if not isinstance(value, str):
        return "missing"
    return value.replace("\r", " ").replace("\n", " ")[:80]
