"""With the observability profile on: does somebody find out when something breaks?"""

from __future__ import annotations

import base64
import json

from test_stack import OFFICE, OFFICE_MAIL, ROOT, decide, http, inside, mail_to, new_enquiry, run, status_of, wait_for


def test_a_service_that_stops_ends_up_in_the_inbox():
    run("docker", "compose", "stop", "policy")
    alert = wait_for(lambda: mail_to(OFFICE_MAIL, containing="policy does not answer"), seconds=180)[0]
    assert "docs/runbook.md#a-service-does-not-answer" in alert["Text"] + alert["HTML"]
    run("docker", "compose", "start", "policy")


def test_a_run_that_fails_also_ends_up_in_the_inbox():
    # The person answers while the rules service is down: nothing is sent, and the office is told.
    wait_for(lambda: inside("policy", "true", check=False).returncode == 0)
    address, _, link = new_enquiry()
    run("docker", "compose", "stop", "policy")
    decide(link, "Send it")
    wait_for(lambda: mail_to(OFFICE_MAIL, containing='A run stopped at "Check the final text"'), seconds=60)
    assert mail_to(address) == []
    assert status_of(address) == "waiting"
    run("docker", "compose", "start", "policy")


def test_the_panel_can_ask_its_questions():
    password = (ROOT / "secrets/grafana_admin").read_text()
    basic = base64.b64encode(f"admin:{password}".encode()).decode()
    status, text = http("GET", f"{OFFICE}/grafana/api/dashboards/uid/office", Authorization=f"Basic {basic}")
    assert status == 200
    for panel in json.loads(text)["dashboard"]["panels"]:
        query = {"queries": panel["targets"], "from": "now-1h", "to": "now"}
        status, answer = http(
            "POST", f"{OFFICE}/grafana/api/ds/query", json.dumps(query).encode(),
            Authorization=f"Basic {basic}", Content_Type="application/json",
        )  # fmt: skip
        assert status == 200, f"{panel['title']}: {answer}"
