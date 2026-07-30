# ComfyUI FLUX.2 OpenRouter Node

[Русская версия](README_RU.md)

Generate or edit images with every Black Forest Labs model currently listed on OpenRouter. The node calls OpenRouter only when ComfyUI explicitly executes it and returns a native ComfyUI `IMAGE`; use Preview Image or Save Image downstream.

## Supported models

| Model | Best for | Reference images |
| --- | --- | ---: |
| `black-forest-labs/flux.2-klein-4b` | Fast, cost-efficient, high-throughput generation and editing | 0–4 |
| `black-forest-labs/flux.2-max` | Highest quality, prompt understanding, and editing consistency | 0–8 |
| `black-forest-labs/flux.2-flex` | Complex text, typography, fine details, and multi-reference editing | 0–8 |
| `black-forest-labs/flux.2-pro` | Production balance of speed, quality, and reliable generation/editing up to 4 MP | 0–8 |

Pricing is controlled by OpenRouter and differs by model, output size, and reference-image megapixels. Check the live [Black Forest Labs model page](https://openrouter.ai/black-forest-labs) before generating.

## Installation

### ComfyUI Manager

1. Start ComfyUI and open **Manager**.
2. Select **Install Custom Nodes** (called **Custom Nodes Manager** in some versions).
3. Search for `ComfyUI Flux OpenRouter Node` or `flux_openrouter_node`, then select **Install**.
4. Wait for the installation queue to finish, restart ComfyUI, and refresh the browser.

If the node does not appear in search, open **Install via Git URL** in Manager and enter:

```text
https://github.com/dkvvn/flux_openrouter_node.git
```

If Manager blocks Git URL or dependency installation, open its `config.ini` (the ComfyUI startup log prints the exact **ComfyUI-Manager config path**) and enable these options:

```ini
[default]
allow_git_url_install = true
allow_pip_install = true
```

Restart ComfyUI before trying the installation again. Current Manager versions normally keep this file under `ComfyUI/user/__manager/config.ini`.

### Standard ComfyUI installation

Clone the node into `ComfyUI/custom_nodes`, then install its dependencies with the same Python interpreter that runs ComfyUI:

```bash
cd /path/to/ComfyUI/custom_nodes
git clone https://github.com/dkvvn/flux_openrouter_node.git
cd flux_openrouter_node
python -m pip install -e .
```

If ComfyUI runs in a virtual environment, activate it before running the commands above. Restart ComfyUI after installation.

### Windows portable installation

Run these commands from the `ComfyUI_windows_portable` directory. The folder is named `python_embeded` in the official portable package:

```powershell
git clone https://github.com/dkvvn/flux_openrouter_node.git .\ComfyUI\custom_nodes\flux_openrouter_node
.\python_embeded\python.exe -m pip install -e .\ComfyUI\custom_nodes\flux_openrouter_node
```

Restart ComfyUI with the usual portable launcher. After startup, confirm that **OpenRouter/image → FLUX.2 via OpenRouter** appears in the Add Node menu.

### Configure the API key

Create an OpenRouter key at [openrouter.ai/keys](https://openrouter.ai/keys). Set `OPENROUTER_API_KEY` in the environment that launches ComfyUI, or connect the generator's `api_key` socket. Reading it through **Read Environment Variable** avoids storing the secret in workflow JSON or image metadata.

Linux/macOS, from the ComfyUI directory:

```bash
export OPENROUTER_API_KEY="your-key"
python main.py
```

PowerShell, from the ComfyUI directory:

```powershell
$env:OPENROUTER_API_KEY = "your-key"
python main.py
```

For Windows portable, set the variable before starting the launcher so ComfyUI inherits it:

```powershell
$env:OPENROUTER_API_KEY = "your-key"
.\run_nvidia_gpu.bat
```

Environment variables set this way last only for the current terminal session. To keep the key across restarts, configure it in the service, shell profile, shortcut, or launcher that starts ComfyUI.

## Usage

1. Add **OpenRouter/image → FLUX.2 via OpenRouter**.
2. Enter instructions in the multiline `prompt` text input, or optionally connect a `STRING` from another node to `prompt_input`. A connected value overrides the text widget. Text-to-image requests require a prompt; reference-image edits may leave it empty.
3. Optionally connect a `STRING` to `api_key`; otherwise the node reads `OPENROUTER_API_KEY` when it executes.
4. Select a model, aspect ratio, output format, and seed.
5. For image editing, connect independent sources directly to `image_1` through `image_8`. Assign their roles in the prompt, such as “copy the style from image 1 and the pose from image 2” or “merge the subjects from images 1–3.”
6. Connect the output to Preview Image or Save Image, then queue the workflow.

The numbered sockets each accept one image, allow different dimensions, and preserve connection order. Start at `image_1` and connect without gaps. Klein 4B accepts at most four references; Max, Flex, and Pro accept at most eight. See `example_workflows/flux2_flex_style_pose.json` and `example_workflows/flux2_pro_merge_images.json` for direct multi-image wiring.

### Read the key from the environment

Add **OpenRouter/config → Read Environment Variable** and connect its output to `api_key`. Its `variable_name` defaults to `OPENROUTER_API_KEY`. The key is read only when the workflow executes and is not saved as a widget value.

### Controls

- **prompt:** optional multiline editing instructions. It is required when no reference image is connected.
- **prompt_input:** optional connected `STRING` from another node. When connected, it overrides the `prompt` text widget.
- **aspect_ratio:** `1:1`, `4:3`, `3:4`, `3:2`, `2:3`, `16:9`, `9:16`, `21:9`, or `auto`.
- **output_format:** `png` or `jpeg`. Both decode to a CPU `float32` BHWC ComfyUI image.
- **seed:** sent on every request for reproducibility and explicit ComfyUI cache invalidation. Change the seed when you intend to purchase another generation.
- **steps:** BFL provider passthrough option. `0` omits it; otherwise use 1–50.
- **guidance:** BFL provider passthrough option. `0` omits it; otherwise use 1.5–10.
- **safety_tolerance:** BFL moderation setting from 0 (strictest) to 5 (least strict).

The equivalent OpenRouter request is:

```python
import os
import requests

response = requests.post(
    "https://openrouter.ai/api/v1/images",
    headers={
        "Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}",
        "Content-Type": "application/json",
    },
    json={
        "model": "black-forest-labs/flux.2-pro",
        "prompt": "A serene mountain landscape at sunset with dramatic clouds",
        "aspect_ratio": "16:9",
        "output_format": "png",
        "n": 1,
        "seed": 42,
        "provider": {
            "options": {
                "black-forest-labs": {
                    "steps": 30,
                    "guidance": 3,
                    "safety_tolerance": 2,
                }
            }
        },
    },
    timeout=(10, 300),
)
response.raise_for_status()
image_base64 = response.json()["data"][0]["b64_json"]
```

## Cost, privacy, and caching

- Executing the node sends the prompt, selected settings, and connected reference images to OpenRouter and Black Forest Labs.
- Each uncached execution can spend OpenRouter credits. The node does not submit during import, schema discovery, or validation.
- The node never retries paid POST requests automatically. A read timeout can be ambiguous: the provider may have accepted the request even though ComfyUI did not receive the result.
- ComfyUI may reuse a cached result when all effective inputs are unchanged. Use the seed control to make a new paid generation intentional.
- Prompts, image bytes, response bodies, and credentials are not logged or retained by the node.

## Troubleshooting

- **`Connect api_key or set OPENROUTER_API_KEY`:** connect a key string or set the variable in the process that launches ComfyUI and restart it.
- **401:** the key is invalid or disabled.
- **402:** the account lacks credits or hit its spending limit.
- **403:** permission, moderation, or guardrail rejection.
- **429/503:** wait for the reported `Retry-After` interval before manually queuing again.
- **502:** the upstream model/provider failed. The node does not automatically retry because generation may cost money.
- **Reference limit error:** reduce the connected image batch to four items for Klein 4B or eight for the other models.
- **Multiple images:** connect one source per socket from `image_1` upward without gaps. Sources do not need matching dimensions, and the model limit applies to the total connected images.

## Development

Normal tests mock the HTTP boundary and never call OpenRouter:

```bash
python -m pip install -e ".[dev]"
python -m ruff check .
python -m ruff format --check .
python -m pytest
python -m mypy .
pre-commit run --all-files
```

There are no live/spending tests.

## Sources

Implementation follows OpenRouter's live model capability records and dedicated Image API documentation:

- [Black Forest Labs models on OpenRouter](https://openrouter.ai/black-forest-labs)
- [OpenRouter Image API](https://openrouter.ai/docs/guides/overview/multimodal/image-generation)
- [FLUX.2 image editing](https://docs.bfl.ai/flux_2/flux2_image_editing)
- [FLUX.2 text to image](https://docs.bfl.ai/flux_2/flux2_text_to_image)
