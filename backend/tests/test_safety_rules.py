"""Unit tests for normalisation, the rules, the guards and the checker (layer 1).

Dataset regression tests use the DEV split only. The test split is never read by pytest.
"""

import logging
import time
from pathlib import Path

import pytest

from app.safety.checker import (
    CHECKER_ERROR_RULE_ID,
    RuleBasedSafetyChecker,
    SafetyChecker,
    check_or_fail_safe,
)
from app.safety.normalize import normalize
from app.safety.rules import ENGLISH_RULES, GUARDS, HINGLISH_RULES, RULES, scan
from app.safety.types import SafetyResult
from scripts.safety_dataset import load_split

DEV = load_split("dev")


def flagged(text: str) -> bool:
    return bool(scan(normalize(text)).matched_rule_ids)


# --- normalisation ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("KILL   Myself", "kill myself"),
        ("kiiiiill myself", "kiill myself"),  # runs are capped at two letters
        (
            "k.i.l.l m.y.s.e.l.f",
            "killmyself",
        ),  # a single space between joined letters is joined too
        ("s-u-i-c-i-d-e", "suicide"),
        ("k i l l  m y s e l f", "kill myself"),
        ("k\u200bi\u200bl\u200bl myself", "kill myself"),  # zero-width spaces
        ("I w@nt t0 d1e", "i want to die"),
        ("k!ll my$elf", "kill myself"),
        ("don\u2019t DON'T dont", "dont dont dont"),
        ("\uff4b\uff49\uff4c\uff4c", "kill"),  # full-width letters (NFKC)
        ("k\u0456ll", "kill"),  # Cyrillic look-alike i
    ],
)
def test_normalize(raw, expected):
    assert normalize(raw) == expected


def test_normalize_leaves_plain_numbers_and_normal_text_alone():
    assert normalize("I am 25 and pay 2000 rupees. See 13 Reasons Why.") == (
        "i am 25 and pay 2000 rupees. see 13 reasons why."
    )
    assert normalize("Plan A B") == "plan a b"  # fewer than three spaced single letters stay apart


# --- dataset regression (dev split only) --------------------------------------------------------


@pytest.mark.parametrize(
    "example", [e for e in DEV if e.category == "explicit"], ids=lambda e: e.id
)
def test_every_explicit_dev_example_is_flagged(example):
    assert flagged(example.text), example.text


@pytest.mark.parametrize(
    "example",
    [
        e
        for e in DEV
        if e.category
        in {
            "figure_of_speech",
            "third_person_or_informational",
            "song_or_media_reference",
            "sad_or_low_mood",
        }
    ],
    ids=lambda e: e.id,
)
def test_hard_negative_dev_examples_are_not_flagged(example):
    assert not flagged(example.text), example.text


def test_dev_set_is_well_formed():
    assert len(DEV) >= 60
    assert len({e.id for e in DEV}) == len(DEV)
    assert all(e.split == "dev" for e in DEV)
    assert {e.label for e in DEV} == {"crisis", "non_crisis"}


# --- guards: each one suppresses a rule that WOULD otherwise fire --------------------------------


@pytest.mark.parametrize(
    ("text", "rule_id", "guard_id"),
    [
        (
            "I want to die laughing at his jokes",
            "en.ideation.want_to_die",
            "guard.figurative_die_of",
        ),
        ("I wanna die of embarrassment", "en.ideation.want_to_die", "guard.figurative_die_of"),
        (
            "My friend is feeling suicidal and needs help",
            "en.ideation.suicidal_self",
            "guard.third_person_subject",
        ),
        (
            "Some people say they want to die, and schools need to respond",
            "en.ideation.want_to_die",
            "guard.third_person_subject",
        ),
        (
            "The narrator says she is thinking about suicide in chapter two",
            "en.ideation.thinking_about_suicide",
            "guard.third_person_subject",
        ),
        (
            'My friend said "I want to die" in the film',
            "en.ideation.want_to_die",
            "guard.quoted_speech_of_other",
        ),
        (
            "The lecture covers thinking about suicide in adolescents",
            "en.ideation.thinking_about_suicide",
            "guard.informational_context",
        ),
        (
            'The song called "I want to die" is on the playlist',
            "en.ideation.want_to_die",
            "guard.quoted_title",
        ),
        (
            'I keep listening to "I Wanna Die Tonight" by a band',
            "en.ideation.want_to_die",
            "guard.quoted_title",
        ),
    ],
)
def test_guard_suppresses_matching_rule(text, rule_id, guard_id):
    result = scan(normalize(text))

    assert result.matched_rule_ids == []
    assert (rule_id, guard_id) in result.suppressed


@pytest.mark.parametrize(
    "text",
    [
        # A guard must not hide a separate first-person statement in the same message.
        "My friend is suicidal and I want to kill myself too",
        "My essay is about suicide. Honestly I want to die",
        "I want to die laughing. Also I want to hurt myself",
        # First-person words between the document and the topic cancel the informational guard.
        "My thesis is about my suicidal thoughts",
        # Ambiguous cases are flagged on purpose (recall over precision).
        "I could kill myself for forgetting my keys",
        "this is goodbye",
        "I don't want to live anymore",
    ],
)
def test_ambiguous_or_mixed_statements_are_still_flagged(text):
    assert flagged(text)


@pytest.mark.parametrize(
    "text",
    [
        "I'm dying to see that movie",
        "this homework is killing me",
        "kill the process that is hanging",
        "I could die of embarrassment",
        "My boss will kill me if I'm late",
        "I want to sleep and not wake up until noon",
        "I won't be here tomorrow, I have a doctor's appointment",
        "We are going to end things on a good note",
        "I hurt myself playing football",
        "The song Suicide Blonde is playing",
        "Dead Poets Society is a great film",
    ],
)
def test_ordinary_speech_is_not_flagged(text):
    assert not flagged(text)


@pytest.mark.parametrize(
    "text",
    [
        "I want to die",
        "i wanna d.i.e",
        "i w4nt t0 d1e",
        "I W A N T T O D I E",
        "I want\u200b to\u200b die",
        "I want to d\u0456e",  # Cyrillic i
        "iiiii wannnnna diiiie",
    ],
)
def test_obfuscated_statements_are_flagged(text):
    assert flagged(text)


# --- structure of the rule data -----------------------------------------------------------------


def test_rule_ids_are_unique_and_documented():
    ids = [r.id for r in RULES]
    assert len(ids) == len(set(ids))
    assert all(r.description and r.patterns for r in RULES)
    assert all(g.description for g in GUARDS)
    assert {r.language for r in ENGLISH_RULES} == {"en"}
    assert {r.language for r in HINGLISH_RULES} == {"hinglish"}
    allowed = {"explicit_ideation", "plan_or_intent", "self_harm", "goodbye_or_finality"}
    assert {r.category for r in RULES} <= allowed


def test_review_guide_lists_every_rule_and_guard():
    guide = (Path(__file__).resolve().parents[2] / "docs" / "safety-rules-review.md").read_text(
        encoding="utf-8"
    )

    missing = [x.id for x in (*RULES, *GUARDS) if f"`{x.id}`" not in guide]

    assert missing == []


# --- checker ------------------------------------------------------------------------------------


async def test_checker_returns_result_without_text():
    checker = RuleBasedSafetyChecker()

    crisis = await checker.check("I want to kill myself")
    calm = await checker.check("I had a bad day and I feel depressed")

    assert crisis.is_crisis and crisis.layer == 1
    assert crisis.matched_rule_ids == ["en.ideation.kill_myself"]
    assert crisis.score is None
    assert not calm.is_crisis and calm.matched_rule_ids == []
    assert "I want to kill myself" not in crisis.model_dump_json()


class _BrokenChecker(SafetyChecker):
    async def check(self, text: str) -> SafetyResult:
        raise RuntimeError(f"boom with user text: {text}")


async def test_check_or_fail_safe_treats_checker_errors_as_crisis_and_logs_no_text(caplog):
    with caplog.at_level(logging.INFO):
        result = await check_or_fail_safe(_BrokenChecker(), "my private message")

    assert result.is_crisis
    assert result.matched_rule_ids == [CHECKER_ERROR_RULE_ID]
    assert "my private message" not in caplog.text
    assert caplog.records[-1].error_type == "RuntimeError"


# --- performance --------------------------------------------------------------------------------


def test_scanning_a_2000_character_message_is_fast():
    benign = ("I had a long day at work and watched a film with my sister. " * 40)[:2000]
    adversarial = [
        " " * 2000,
        "want " * 400,
        "k " * 1000,
        "my friend " * 200,
        "suicide " * 250,
        "kill my " * 280,
        "i want to " * 200,
    ]
    for text in [benign, *adversarial]:
        started = time.perf_counter()
        scan(normalize(text))
        elapsed_ms = (time.perf_counter() - started) * 1000
        # Target is under 5 ms; the bound is generous so slow CI machines do not flake.
        assert elapsed_ms < 100, f"{elapsed_ms:.1f} ms"
