# FLUX.2 via OpenRouter

Generates or edits one image through OpenRouter's paid Image API. Connect `api_key` or set `OPENROUTER_API_KEY` in the ComfyUI process environment.

## Inputs

| Parameter | Type | Description |
| --- | --- | --- |
| `prompt` | STRING | Optional multiline editing instructions. Required when no reference image is connected. |
| `prompt_input` | STRING | Optional connection from another node. Overrides the `prompt` text widget when connected. |
| `model` | select | FLUX.2 Klein 4B, Max, Flex, or Pro. |
| `aspect_ratio` | select | Output ratio, including `auto`. |
| `output_format` | select | PNG or JPEG provider output. |
| `seed` | INT | Fixed request seed; change it only when another paid generation is intended. |
| `steps` | INT | `0` uses the provider default; otherwise 1–50. |
| `guidance` | FLOAT | `0` uses the provider default; otherwise 1.5–10. |
| `safety_tolerance` | INT | Moderation tolerance from 0 through 5. |
| `api_key` | STRING | Optional connection-only API key input. Use Read Environment Variable to keep the value out of workflow JSON. |
| `image_1` … `image_8` | IMAGE | Optional direct reference connections for style, pose, subject, or merge roles. |

Connect independent sources directly from `image_1` upward without gaps and identify their roles by number in the prompt. Each numbered socket accepts one image, and different sockets may use different dimensions. Klein 4B accepts at most four references; Max, Flex, and Pro accept at most eight.

## Output

| Output | Type | Description |
| --- | --- | --- |
| `image` | IMAGE | One CPU float32 BHWC image for Preview Image, Save Image, or another image node. |

Queueing an uncached execution may spend OpenRouter credits. The node does not retry paid POST requests automatically.
