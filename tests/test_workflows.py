"""Things a workflow file must never carry, checked without starting anything."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

FILES = sorted((Path(__file__).resolve().parent.parent / "n8n" / "workflows").glob("*.json"))
SAFE_NODES = {
    "emailSend", "errorTrigger", "httpRequest", "if", "postgres", "respondToWebhook", "stickyNote", "switch", "wait", "webhook",
}  # fmt: skip


@pytest.fixture(params=FILES, ids=lambda path: path.stem)
def workflow(request) -> dict:
    return json.loads(request.param.read_text(encoding="utf8"))


def nodes(workflow: dict, kind: str) -> list[dict]:
    return [node for node in workflow["nodes"] if node["type"] == f"n8n-nodes-base.{kind}"]


def test_only_the_kinds_of_node_we_know(workflow):
    assert {node["type"].removeprefix("n8n-nodes-base.") for node in workflow["nodes"]} <= SAFE_NODES


def test_no_data_from_a_real_run_was_saved_with_it(workflow):
    assert workflow["pinData"] == {}
    assert "staticData" not in workflow


def test_every_arrow_goes_somewhere(workflow):
    names = {node["name"] for node in workflow["nodes"]}
    for source, outputs in workflow["connections"].items():
        assert source in names
        assert {target["node"] for branch in outputs["main"] for target in branch} <= names


def test_it_only_talks_to_services_of_this_stack(workflow):
    for node in nodes(workflow, "httpRequest"):
        assert node["parameters"]["url"].startswith(("http://policy:8000/", "http://model:11434/")), node["name"]


def test_the_database_is_asked_with_parameters_and_only_through_its_verbs(workflow):
    for node in nodes(workflow, "postgres"):
        query = node["parameters"]["query"]
        assert "{{" not in query, node["name"]
        assert query.startswith("SELECT "), node["name"]
        assert "enquiries" not in query, node["name"]


def test_no_reply_leaves_before_the_queue_hands_it_over(workflow):
    to_customers = [
        node["name"] for node in nodes(workflow, "emailSend") if "lumen.example" not in node["parameters"]["toEmail"]
    ]
    for name in to_customers:
        before = [s for s, o in workflow["connections"].items() for b in o["main"] for t in b if t["node"] == name]
        assert before == ["Take it from the queue"]
