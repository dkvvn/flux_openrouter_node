# mypy: ignore-errors

import json
import re
from pathlib import Path

import pytest

from src.flux_openrouter_node import openrouter
from src.flux_openrouter_node.nodes import ASPECT_RATIOS, MODEL_CONFIG, NODE_CLASS_MAPPINGS, OUTPUT_FORMATS, FluxOpenRouterGenerate

EXAMPLE_DIR = Path(__file__).parents[1] / "example_workflows"
EXAMPLES = {
    "flux2_klein_4b_text_to_image.json": ("black-forest-labs/flux.2-klein-4b", "text_to_image"),
    "flux2_klein_4b_text_to_image_2_3.json": ("black-forest-labs/flux.2-klein-4b", "text_to_image"),
    "flux2_klein_4b_image_edit.json": ("black-forest-labs/flux.2-klein-4b", "image_edit"),
    "flux2_max_text_to_image.json": ("black-forest-labs/flux.2-max", "text_to_image"),
    "flux2_max_image_edit.json": ("black-forest-labs/flux.2-max", "image_edit"),
    "flux2_flex_text_to_image.json": ("black-forest-labs/flux.2-flex", "text_to_image"),
    "flux2_flex_image_edit.json": ("black-forest-labs/flux.2-flex", "image_edit"),
    "flux2_flex_style_pose.json": ("black-forest-labs/flux.2-flex", "style_pose"),
    "flux2_pro_text_to_image.json": ("black-forest-labs/flux.2-pro", "text_to_image"),
    "flux2_pro_image_edit.json": ("black-forest-labs/flux.2-pro", "image_edit"),
    "flux2_pro_merge_images.json": ("black-forest-labs/flux.2-pro", "merge"),
}
DIRECT_REFERENCE_COUNTS = {
    "flux2_flex_style_pose.json": 2,
    "flux2_pro_merge_images.json": 3,
}
SECRET = re.compile(r"(?:sk-[A-Za-z0-9_-]{8,}|bearer\s+\S+|authorization\s*:|api[_ -]?key\s*[:=])", re.IGNORECASE)
URL_OR_DATA = re.compile(r"(?:https?://|data:[^;,]+(?:;base64)?,)", re.IGNORECASE)
ABSOLUTE_PATH = re.compile(r"(?:^|[\s\"'])(?:[A-Za-z]:[\\/]|\\\\|/(?:[^/\s]+/)+)")
EMAIL = re.compile(r"\b[^\s@]+@[^\s@]+\.[^\s@]+\b")


@pytest.fixture(autouse=True)
def block_transport(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("example workflow tests must not use network transport")

    monkeypatch.setattr(openrouter.requests, "post", fail)
    monkeypatch.setattr(openrouter.requests, "get", fail)


def load_examples():
    return {path.name: json.loads(path.read_text(encoding="utf-8")) for path in EXAMPLE_DIR.glob("*.json")}


def one_node(workflow, node_type):
    nodes = [node for node in workflow["nodes"] if node["type"] == node_type]
    assert len(nodes) == 1
    return nodes[0]


def link_for_input(workflow, node, input_name):
    socket_index = next(index for index, item in enumerate(node["inputs"]) if item["name"] == input_name)
    link_id = node["inputs"][socket_index]["link"]
    return next(link for link in workflow["links"] if link[0] == link_id), socket_index


def test_example_inventory_covers_every_model_and_mode():
    workflows = load_examples()

    assert set(workflows) == set(EXAMPLES)
    assert {(model, mode) for model, mode in EXAMPLES.values() if mode in ("text_to_image", "image_edit")} == {
        (model, mode) for model in MODEL_CONFIG for mode in ("text_to_image", "image_edit")
    }
    assert {mode for _, mode in EXAMPLES.values()} == {"text_to_image", "image_edit", "style_pose", "merge"}


def test_workflows_use_importable_frontend_format_and_registered_node():
    allowed_types = {"FluxOpenRouterGenerate", "FluxOpenRouterReadEnv", "EmptyImage", "PreviewImage"}
    for workflow in load_examples().values():
        assert workflow["version"] == 0.4
        assert isinstance(workflow["last_node_id"], int)
        assert isinstance(workflow["last_link_id"], int)
        assert workflow["groups"] == []
        assert workflow["config"] == {}
        assert {node["type"] for node in workflow["nodes"]} <= allowed_types
        assert tuple(NODE_CLASS_MAPPINGS) == ("FluxOpenRouterGenerate", "FluxOpenRouterReadEnv")

        nodes = {node["id"]: node for node in workflow["nodes"]}
        links = {link[0]: link for link in workflow["links"]}
        assert len(nodes) == len(workflow["nodes"])
        assert len(links) == len(workflow["links"])
        for node in nodes.values():
            assert isinstance(node["id"], int)
            assert len(node["pos"]) == 2
            assert len(node["size"]) == 2
            assert isinstance(node["properties"], dict)
            for index, socket in enumerate(node["inputs"]):
                link = links[socket["link"]]
                assert link[3:5] == [node["id"], index]
                assert link[5] == socket["type"]
            for index, socket in enumerate(node["outputs"]):
                for link_id in socket.get("links") or []:
                    link = links[link_id]
                    assert link[1:3] == [node["id"], index]
                    assert link[5] == socket["type"]


def test_generator_widgets_and_sockets_are_derived_from_complete_schema():
    schema = FluxOpenRouterGenerate.INPUT_TYPES()
    required_names = list(schema["required"])
    optional_names = set(schema["optional"])
    optional_widget_names = ["prompt"]
    represented_optional = set()

    for workflow in load_examples().values():
        generator = one_node(workflow, "FluxOpenRouterGenerate")
        values = list(generator["widgets_values"])
        seed_index = required_names.index("seed")
        assert len(values) == len(required_names) + len(optional_widget_names) + 1
        assert values.pop(seed_index + 1) == "fixed"
        controls = dict(zip(required_names + optional_widget_names, values, strict=True))
        assert set(controls) == set(schema["required"]) | set(optional_widget_names)

        sockets = {item["name"] for item in generator["inputs"]}
        assert sockets <= optional_names
        represented_optional.update(sockets)

    assert represented_optional == {"api_key", "image_1", "image_2", "image_3"}
    assert represented_optional <= optional_names
    assert {f"image_{index}" for index in range(1, 9)} <= optional_names


def test_generator_controls_are_valid_and_cover_all_exposed_choices():
    formats = set()
    ratios = set()
    steps = set()
    guidance = set()
    safety = set()

    for filename, workflow in load_examples().items():
        generator = one_node(workflow, "FluxOpenRouterGenerate")
        model, aspect_ratio, output_format, seed, seed_mode, step_count, guide, tolerance, prompt = generator["widgets_values"]

        assert model == EXAMPLES[filename][0]
        assert "\n" in prompt and prompt.strip()
        assert seed_mode == "fixed"
        assert (
            FluxOpenRouterGenerate.VALIDATE_INPUTS(model, aspect_ratio, output_format, seed, step_count, guide, tolerance, prompt) is True
        )
        formats.add(output_format)
        ratios.add(aspect_ratio)
        steps.add(step_count)
        guidance.add(guide)
        safety.add(tolerance)

    assert formats == set(OUTPUT_FORMATS)
    assert ratios == set(ASPECT_RATIOS)
    assert 0 in steps and any(value > 0 for value in steps)
    assert 0 in guidance and any(value > 0 for value in guidance)
    assert len(safety) > 1


def test_reference_limits_are_pinned_for_every_model():
    assert {model: config["max_references"] for model, config in MODEL_CONFIG.items()} == {
        "black-forest-labs/flux.2-klein-4b": 4,
        "black-forest-labs/flux.2-max": 8,
        "black-forest-labs/flux.2-flex": 8,
        "black-forest-labs/flux.2-pro": 8,
    }


def test_graph_wiring_keeps_modes_separate_and_one_paid_node_per_file():
    for filename, workflow in load_examples().items():
        mode = EXAMPLES[filename][1]
        generator = one_node(workflow, "FluxOpenRouterGenerate")
        preview = one_node(workflow, "PreviewImage")
        assert sum(node["type"] == "FluxOpenRouterGenerate" for node in workflow["nodes"]) == 1

        preview_link, preview_index = link_for_input(workflow, preview, "images")
        assert preview_link == [preview_link[0], generator["id"], 0, preview["id"], preview_index, "IMAGE"]

        key_reader = one_node(workflow, "FluxOpenRouterReadEnv")
        assert key_reader["widgets_values"] == ["OPENROUTER_API_KEY"]
        key_link, key_index = link_for_input(workflow, generator, "api_key")
        assert key_link == [key_link[0], key_reader["id"], 0, generator["id"], key_index, "STRING"]

        numbered_inputs = [item for item in generator["inputs"] if item["name"].startswith("image_")]
        if mode in ("image_edit", "style_pose", "merge"):
            expected_count = DIRECT_REFERENCE_COUNTS.get(filename, 2 if filename == "flux2_flex_image_edit.json" else 1)
            assert [item["name"] for item in numbered_inputs] == [f"image_{index}" for index in range(1, expected_count + 1)]
            references = [node for node in workflow["nodes"] if node["type"] == "EmptyImage"]
            assert len(references) == expected_count
            assert all(reference["widgets_values"][2] == 1 for reference in references)
            if mode in ("style_pose", "merge"):
                assert len({tuple(reference["widgets_values"][:2]) for reference in references}) == expected_count
            for index, reference in enumerate(references, start=1):
                image_link, image_index = link_for_input(workflow, generator, f"image_{index}")
                assert image_link == [image_link[0], reference["id"], 0, generator["id"], image_index, "IMAGE"]
        else:
            assert numbered_inputs == []
            assert not [node for node in workflow["nodes"] if node["type"] == "EmptyImage"]


def test_examples_contain_no_secrets_pii_remote_data_or_absolute_paths():
    for path in EXAMPLE_DIR.glob("*.json"):
        raw = path.read_text(encoding="utf-8")
        assert not SECRET.search(raw)
        assert not URL_OR_DATA.search(raw)
        assert not ABSOLUTE_PATH.search(raw)
        assert not EMAIL.search(raw)
