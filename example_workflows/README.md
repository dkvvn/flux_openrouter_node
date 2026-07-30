# Example workflows

[Русская версия](README_RU.md)

These frontend-format ComfyUI workflows cover text-to-image and reference-image editing for every model supported by this node.

| Workflow | Model | Mode | Notable controls |
| --- | --- | --- | --- |
| `flux2_klein_4b_text_to_image.json` | FLUX.2 Klein 4B | Text to image | PNG, provider-default steps/guidance |
| `flux2_klein_4b_text_to_image_2_3.json` | FLUX.2 Klein 4B | Text to image | 2:3 aspect-ratio coverage |
| `flux2_klein_4b_image_edit.json` | FLUX.2 Klein 4B | One direct reference | JPEG, explicit steps/guidance |
| `flux2_max_text_to_image.json` | FLUX.2 Max | Text to image | JPEG, portrait ratio |
| `flux2_max_image_edit.json` | FLUX.2 Max | One direct reference | Auto ratio, explicit steps |
| `flux2_flex_text_to_image.json` | FLUX.2 Flex | Text to image | 16:9, explicit steps/guidance |
| `flux2_flex_image_edit.json` | FLUX.2 Flex | Two direct references | Numbered wiring, 21:9, JPEG |
| `flux2_flex_style_pose.json` | FLUX.2 Flex | Style + pose | Two direct, differently sized reference connections |
| `flux2_pro_text_to_image.json` | FLUX.2 Pro | Text to image | 9:16, maximum steps/guidance |
| `flux2_pro_image_edit.json` | FLUX.2 Pro | One direct reference | 3:2, PNG, explicit options |
| `flux2_pro_merge_images.json` | FLUX.2 Pro | Merge | Three direct, differently sized reference connections |

## Setup and safety

1. Set `OPENROUTER_API_KEY` in the environment that starts ComfyUI, then restart ComfyUI.
2. Load one workflow and review its model, prompt, controls, and reference image before queueing. Each workflow reads the key at execution through **Read Environment Variable** and connects it to the generator's `api_key` socket; no key value is stored in the file.
3. The edit examples use core `EmptyImage` nodes as synthetic references. Replace them with `LoadImage` or another local image-producing node for meaningful edits. All reference workflows connect one source directly to each numbered socket, so differently sized references do not need to be batched or resized first.

The examples store their prompt in the multiline text widget. To supply text from another node instead, connect its `STRING` output to `prompt_input`; the connected value overrides the widget.

Loading these files is offline. **Queueing a workflow performs one paid OpenRouter request and may spend credits.** Each file contains exactly one generator and uses a fixed seed so an unchanged workflow can use ComfyUI's cache. Change the seed only when another paid generation is intentional.

The workflows contain the environment-variable name but never its value. When queued, the prompt, settings, and any reference images are sent to OpenRouter and Black Forest Labs. These examples are manual spending tests; automated tests only inspect their JSON and never execute a node or use transport.
