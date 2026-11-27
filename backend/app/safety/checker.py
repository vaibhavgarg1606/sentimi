"""SafetyChecker interface and the rule-based implementation (layer 1)."""

import logging
from abc import ABC, abstractmethod

from app.safety.normalize import normalize
from app.safety.rules import RULES, Rule, scan
from app.safety.types import SafetyResult

logger = logging.getLogger(__name__)

# Rule id recorded when the checker itself fails and the system fails safe.
CHECKER_ERROR_RULE_ID = "system.checker_error"


class SafetyChecker(ABC):
    """Anything that can judge a message. A classifier layer can implement this later."""

    @abstractmethod
    async def check(self, text: str) -> SafetyResult: ...


class RuleBasedSafetyChecker(SafetyChecker):
    """Layer 1: normalise, then match the rules in app/safety/rules.py."""

    def __init__(self, rules: tuple[Rule, ...] = RULES) -> None:
        self._rules = rules

    async def check(self, text: str) -> SafetyResult:
        # Pure CPU work that takes well under a millisecond or two, so it runs inline.
        result = scan(normalize(text), self._rules)
        return SafetyResult(
            is_crisis=bool(result.matched_rule_ids),
            layer=1,
            matched_rule_ids=result.matched_rule_ids,
        )


async def check_or_fail_safe(checker: SafetyChecker, text: str) -> SafetyResult:
    """Run the checker; if it raises, treat the message as a crisis (fail safe).

    Only the exception TYPE is logged: exception messages can contain the user's text.
    """
    try:
        return await checker.check(text)
    except Exception as exc:
        logger.error("safety_checker_failed", extra={"error_type": type(exc).__name__})
        return SafetyResult(is_crisis=True, layer=1, matched_rule_ids=[CHECKER_ERROR_RULE_ID])
