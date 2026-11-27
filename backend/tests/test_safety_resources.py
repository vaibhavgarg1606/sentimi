import json
from datetime import date

import pytest

from app.safety.resources import (
    RESOURCES_PATH,
    CrisisResource,
    ResourceContact,
    load_resources,
    resources_for_region,
)
from app.safety.responses import CRISIS_RESPONSE_TEXT


def test_resources_file_loads_and_has_an_owner_verification_notice():
    raw = json.loads(RESOURCES_PATH.read_text(encoding="utf-8"))

    assert "OWNER MUST RE-VERIFY" in raw["_notice"]
    assert len(load_resources()) == len(raw["resources"]) >= 5


def test_every_entry_with_a_contact_has_a_source_and_a_verification_date():
    for resource in load_resources():
        assert resource.last_verified <= date.today(), resource.id
        if resource.contact:
            assert resource.source_url and resource.source_url.startswith("https://"), resource.id


def test_resource_ids_are_unique_and_a_generic_entry_exists():
    resources = load_resources()

    assert len({r.id for r in resources}) == len(resources)
    assert any(r.region == "ANY" and not r.contact for r in resources)


def test_region_filter():
    everything = {r.id for r in resources_for_region(None)}
    india = {r.id for r in resources_for_region("IN")}
    us = {r.id for r in resources_for_region("US")}

    assert everything >= india | us
    assert "in-tele-manas" in india and "us-988" not in india
    assert "us-988" in us and "in-tele-manas" not in us
    for ids in (india, us):
        assert {"intl-find-a-helpline", "any-local-emergency"} <= ids


@pytest.mark.parametrize(
    ("kind", "value"),
    [("phone", "1800 599 0019"), ("phone", "tel:112"), ("sms", "+988"), ("url", "http://x.org")],
)
def test_contact_validation_rejects_bad_values(kind, value):
    with pytest.raises(ValueError):
        ResourceContact(kind=kind, value=value, label="x")


def test_resource_model_round_trips():
    resource = load_resources()[0]

    assert CrisisResource.model_validate(resource.model_dump(mode="json")) == resource


def test_fixed_response_text_is_short_and_makes_no_promises():
    text = CRISIS_RESPONSE_TEXT.lower()

    assert len(CRISIS_RESPONSE_TEXT) < 600
    assert "emergency" in text and "crisis line" in text and "trust" in text
    assert "can't help in an emergency" in text
    for forbidden in ("i promise", "everything will be", "you will be fine", "diagnos"):
        assert forbidden not in text
