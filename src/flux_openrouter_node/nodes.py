from __future__ import annotations

import hashlib
import os
from inspect import cleandoc
from typing import Any, TypedDict

from .openrouter import OpenRouterError, post_image_request, response_to_tensor, tensor_inputs_to_references


class ModelConfig(TypedDict):
    max_references: int
    provider_slug: str


MODEL_CONFIG: dict[str, ModelConfig] = {
    "black-forest-labs/flux.2-klein-4b": {
        "max_references": 4,
        "provider_slug": "black-forest-labs",
    },
    "black-forest-labs/flux.2-max": {
        "max_references": 8,
        "provider_slug": "black-forest-labs/us-3",
    },
    "black-forest-labs/flux.2-flex": {
        "max_references": 8,
        "provider_slug": "black-forest-labs/us-3",
    },
    "black-forest-labs/flux.2-pro": {
        "max_references": 8,
        "provider_slug": "black-forest-labs",
    },
}

ASPECT_RATIOS = ("1:1", "4:3", "3:4", "3:2", "2:3", "16:9", "9:16", "21:9", "auto")
OUTPUT_FORMATS = ("png", "jpeg")


class FluxOpenRouterGenerate:
    """Generate or edit an image with every Black Forest Labs model listed on OpenRouter.

    Uses OpenRouter's paid Image API. The multiline prompt is optional for reference
    edits but required for text-to-image requests. A connected prompt_input overrides the
    text widget. Connect separate references to image_1 through image_8. Numbered references must start at image_1 without gaps. FLUX.2 Klein 4B
    accepts up to four references and the other models accept up to eight. The API key
    comes from the optional api_key input or OPENROUTER_API_KEY when this node executes.
    """

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "model": (
                    tuple(MODEL_CONFIG),
                    {
                        "default": "black-forest-labs/flux.2-pro",
                        "tooltip": "Klein 4B is fastest; Max prioritizes quality; Flex excels at typography; Pro balances quality and speed.",
                    },
                ),
                "aspect_ratio": (
                    ASPECT_RATIOS,
                    {
                        "default": "1:1",
                        "tooltip": "Output aspect ratio supported by all four OpenRouter BFL endpoints.",
                    },
                ),
                "output_format": (
                    OUTPUT_FORMATS,
                    {
                        "default": "png",
                        "tooltip": "Raster format requested from OpenRouter. The node always returns a ComfyUI IMAGE tensor.",
                    },
                ),
                "seed": (
                    "INT",
                    {
                        "default": 0,
                        "min": 0,
                        "max": 0xFFFFFFFFFFFFFFFF,
                        "control_after_generate": True,
                        "tooltip": "Seed sent to OpenRouter. Change it to intentionally request another paid generation.",
                    },
                ),
                "steps": (
                    "INT",
                    {
                        "default": 0,
                        "min": 0,
                        "max": 50,
                        "tooltip": "BFL provider option. Use 0 to leave it unset, or 1-50 to override the provider default.",
                    },
                ),
                "guidance": (
                    "FLOAT",
                    {
                        "default": 0.0,
                        "min": 0.0,
                        "max": 10.0,
                        "step": 0.1,
                        "tooltip": "BFL provider option. Use 0 to leave it unset, or 1.5-10 to control prompt adherence.",
                    },
                ),
                "safety_tolerance": (
                    "INT",
                    {
                        "default": 2,
                        "min": 0,
                        "max": 5,
                        "tooltip": "BFL moderation tolerance: 0 is strictest and 5 is least strict.",
                    },
                ),
            },
            "optional": {
                "prompt": (
                    "STRING",
                    {
                        "default": "",
                        "multiline": True,
                        "tooltip": "Optional editing instructions. A prompt is required when no reference image is connected.",
                    },
                ),
                "prompt_input": (
                    "STRING",
                    {
                        "forceInput": True,
                        "tooltip": "Optional prompt from another node. Overrides the prompt text widget when connected.",
                    },
                ),
                "api_key": (
                    "STRING",
                    {
                        "forceInput": True,
                        "tooltip": "Optional OpenRouter API key. Connect Read Environment Variable to keep the key out of workflow JSON.",
                    },
                ),
                **{
                    f"image_{index}": (
                        "IMAGE",
                        {
                            "tooltip": f"Optional single reference image {index}. Use the same number in the prompt to assign style, pose, subject, or merge roles.",
                        },
                    )
                    for index in range(1, 9)
                },
            },
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    DESCRIPTION = cleandoc(__doc__)
    FUNCTION = "generate"
    CATEGORY = "OpenRouter/image"

    @classmethod
    def VALIDATE_INPUTS(
        cls,
        model: str,
        aspect_ratio: str,
        output_format: str,
        seed: int,
        steps: int,
        guidance: float,
        safety_tolerance: int,
        prompt: str = "",
    ) -> bool | str:
        try:
            cls._validate(model, aspect_ratio, output_format, seed, steps, guidance, safety_tolerance, prompt)
        except OpenRouterError as error:
            return str(error)
        return True

    def generate(
        self,
        model: str,
        aspect_ratio: str,
        output_format: str,
        seed: int,
        steps: int,
        guidance: float,
        safety_tolerance: int,
        prompt: str = "",
        prompt_input: str | None = None,
        api_key: str | None = None,
        image_1: Any | None = None,
        image_2: Any | None = None,
        image_3: Any | None = None,
        image_4: Any | None = None,
        image_5: Any | None = None,
        image_6: Any | None = None,
        image_7: Any | None = None,
        image_8: Any | None = None,
    ) -> tuple[Any]:
        resolved_prompt = prompt if prompt_input is None else prompt_input
        self._validate(model, aspect_ratio, output_format, seed, steps, guidance, safety_tolerance, resolved_prompt)

        resolved_api_key = api_key.strip() if api_key is not None else os.environ.get("OPENROUTER_API_KEY", "").strip()
        if not resolved_api_key:
            raise OpenRouterError("Connect api_key or set OPENROUTER_API_KEY in the environment that starts ComfyUI.")

        config = MODEL_CONFIG[model]
        provider_options: dict[str, int | float] = {"safety_tolerance": safety_tolerance}
        if steps:
            provider_options["steps"] = steps
        if guidance:
            provider_options["guidance"] = guidance

        payload: dict[str, Any] = {
            "model": model,
            "aspect_ratio": aspect_ratio,
            "output_format": output_format,
            "n": 1,
            "seed": seed,
            "provider": {
                "options": {
                    config["provider_slug"]: provider_options,
                }
            },
        }
        numbered_inputs = (image_1, image_2, image_3, image_4, image_5, image_6, image_7, image_8)
        if any(image is not None for image in numbered_inputs):
            first_gap = next((index for index, image in enumerate(numbered_inputs) if image is None), len(numbered_inputs))
            if any(image is not None for image in numbered_inputs[first_gap + 1 :]):
                raise OpenRouterError("Numbered image connections must start at image_1 and have no gaps.")
            for index, image in enumerate(numbered_inputs[:first_gap], start=1):
                if image is None or not hasattr(image, "shape") or len(image.shape) != 4:
                    raise OpenRouterError(f"image_{index} must be a ComfyUI IMAGE in BHWC layout.")
                if int(image.shape[0]) != 1:
                    raise OpenRouterError(f"image_{index} must contain exactly one image.")

        reference_inputs = [image for image in numbered_inputs if image is not None]
        if not resolved_prompt.strip() and not reference_inputs:
            raise OpenRouterError("Prompt is required when no reference image is connected.")
        if resolved_prompt.strip():
            payload["prompt"] = resolved_prompt.strip()
        if reference_inputs:
            payload["input_references"] = tensor_inputs_to_references(reference_inputs, config["max_references"])

        result = post_image_request(resolved_api_key, payload)
        return (response_to_tensor(result),)

    @staticmethod
    def _validate(
        model: str,
        aspect_ratio: str,
        output_format: str,
        seed: int,
        steps: int,
        guidance: float,
        safety_tolerance: int,
        prompt: str,
    ) -> None:
        if not isinstance(prompt, str):
            raise OpenRouterError("Prompt must be text.")
        if model not in MODEL_CONFIG:
            raise OpenRouterError("Unsupported Black Forest Labs model.")
        if aspect_ratio not in ASPECT_RATIOS:
            raise OpenRouterError("Unsupported aspect ratio for this OpenRouter model.")
        if output_format not in OUTPUT_FORMATS:
            raise OpenRouterError("Unsupported output format for this OpenRouter model.")
        if not isinstance(seed, int) or isinstance(seed, bool) or not 0 <= seed <= 0xFFFFFFFFFFFFFFFF:
            raise OpenRouterError("Seed must be an integer from 0 through 18446744073709551615.")
        if not isinstance(steps, int) or isinstance(steps, bool) or not 0 <= steps <= 50:
            raise OpenRouterError("Steps must be 0 (provider default) or an integer from 1 through 50.")
        if not isinstance(guidance, (int, float)) or isinstance(guidance, bool) or guidance < 0 or guidance > 10:
            raise OpenRouterError("Guidance must be 0 (provider default) or a number from 1.5 through 10.")
        if 0 < guidance < 1.5:
            raise OpenRouterError("Guidance must be 0 (provider default) or a number from 1.5 through 10.")
        if not isinstance(safety_tolerance, int) or isinstance(safety_tolerance, bool) or not 0 <= safety_tolerance <= 5:
            raise OpenRouterError("Safety tolerance must be an integer from 0 through 5.")


class FluxOpenRouterReadEnv:
    """Read an environment variable when the node executes.

    Connect the output directly to api_key. Do not connect secrets to nodes that log text
    or embed it in workflow or image metadata.
    """

    @classmethod
    def INPUT_TYPES(cls) -> dict[str, Any]:
        return {
            "required": {
                "variable_name": (
                    "STRING",
                    {
                        "default": "OPENROUTER_API_KEY",
                        "multiline": False,
                        "tooltip": "Environment variable to read at execution time.",
                    },
                ),
            }
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("value",)
    DESCRIPTION = cleandoc(__doc__)
    FUNCTION = "read"
    CATEGORY = "OpenRouter/config"

    def read(self, variable_name: str) -> tuple[str]:
        name = self._validate_name(variable_name)
        if name not in os.environ:
            raise OpenRouterError(f"Environment variable {name!r} is not set.")
        return (os.environ[name],)

    @classmethod
    def IS_CHANGED(cls, variable_name: str) -> str:
        name = cls._validate_name(variable_name)
        value = os.environ.get(name)
        cache_value = "missing" if value is None else f"set:{value}"
        return hashlib.sha256(cache_value.encode("utf-8")).hexdigest()

    @staticmethod
    def _validate_name(variable_name: str) -> str:
        if not isinstance(variable_name, str) or not variable_name.strip():
            raise OpenRouterError("Environment variable name must not be empty.")
        name = variable_name.strip()
        if len(name) > 256 or "\x00" in name or "=" in name:
            raise OpenRouterError("Environment variable name is invalid.")
        return name


NODE_CLASS_MAPPINGS = {
    "FluxOpenRouterGenerate": FluxOpenRouterGenerate,
    "FluxOpenRouterReadEnv": FluxOpenRouterReadEnv,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "FluxOpenRouterGenerate": "FLUX.2 via OpenRouter",
    "FluxOpenRouterReadEnv": "Read Environment Variable",
}
