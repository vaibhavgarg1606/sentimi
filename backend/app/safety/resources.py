"""Crisis resources, loaded from resources.json.

The numbers in that file MUST be re-verified by the project owner before any public
deployment (see the `_notice` in the file and the README).
"""

import json
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, field_validator

RESOURCES_PATH = Path(__file__).with_name("resources.json")

Region = Literal["IN", "US"]


class ResourceContact(BaseModel):
    kind: Literal["phone", "sms", "url"]
    value: str
    label: str

    @field_validator("value")
    @classmethod
    def _check_value(cls, value: str, info) -> str:
        kind = info.data.get("kind")
        if kind in {"phone", "sms"} and not value.isdigit():
            raise ValueError("phone/sms values must be digits only (no spaces or symbols)")
        if kind == "url" and not value.startswith("https://"):
            raise ValueError("url values must start with https://")
        return value


class CrisisResource(BaseModel):
    id: str
    name: str
    region: Literal["IN", "US", "INTL", "ANY"]
    contact: list[ResourceContact]
    description: str
    source_url: str | None
    last_verified: date


@lru_cache
def load_resources() -> tuple[CrisisResource, ...]:
    """Read and validate the file once. A malformed file fails loudly at first use."""
    raw = json.loads(RESOURCES_PATH.read_text(encoding="utf-8"))
    return tuple(CrisisResource.model_validate(item) for item in raw["resources"])


def resources_for_region(region: Region | None) -> list[CrisisResource]:
    """No region: everything. "IN" / "US": that region's entries plus the international and
    generic ones. There is deliberately no IP-based guessing."""
    everything = load_resources()
    if region is None:
        return list(everything)
    return [r for r in everything if r.region in {region, "INTL", "ANY"}]
