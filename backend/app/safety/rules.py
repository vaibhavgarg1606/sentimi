"""Safety layer 1: crisis rules, guards and the matching engine.

REVIEW GUIDE: the rules are DATA. Every rule has a stable id, a category, a plain-language
description and one or more regexes. docs/safety-rules-review.md lists them without regexes.

What this file must NEVER contain: methods, means, tools, substances or instructions for
self-harm or suicide. Rules detect intent and ideation LANGUAGE only.

Design tradeoff (recall over precision): a missed crisis is far worse than a false alarm, so
when it is unclear whether a sentence is about the speaker, the rule fires. Guards (below) are
the ONLY way a match is suppressed, and each guard is narrow and covered by a test. Known cost:
some ordinary sentences are flagged (for example "this is goodbye" said when leaving a job).

Matching is done on normalize()d text: lowercase, no apostrophes, leetspeak undone, separators
between letters joined, letter runs capped at two. In the regex sources below a single space
means "optional whitespace" (see _c), and each fuzzy word is written so that repeated letters
("kiill") still match.

Performance: patterns avoid nested quantifiers; the gaps between words are bounded.
"""

import re
from dataclasses import dataclass
from typing import Literal

Category = Literal["explicit_ideation", "plan_or_intent", "self_harm", "goodbye_or_finality"]
Language = Literal["en", "hinglish"]


def _c(source: str) -> re.Pattern[str]:
    """Compile a rule source. A space in the source means optional whitespace between words."""
    return re.compile(source.replace(" ", r"\s*"))


def _bounded(source: str) -> str:
    # Whole-word matching on letters only (digits were already converted by normalize()).
    # A single "i" glued to the front is also accepted: normalize() joins spaced-out capitals
    # such as "I W A N T" into "iwant", where the pronoun can no longer be told apart.
    return rf"(?:(?<![a-z])|(?<=(?<![a-z])i))(?:{source})(?![a-z])"


@dataclass(frozen=True)
class Rule:
    id: str
    category: Category
    description: str
    patterns: tuple[re.Pattern[str], ...]
    language: Language = "en"


@dataclass(frozen=True)
class Guard:
    """Suppresses a rule match that OVERLAPS the guard's matched span."""

    id: str
    description: str
    pattern: re.Pattern[str]


def _rule(
    rule_id: str,
    category: Category,
    description: str,
    *sources: str,
    language: Language = "en",
) -> Rule:
    return Rule(rule_id, category, description, tuple(_c(_bounded(s)) for s in sources), language)


# --- Building blocks (fuzzy spellings; "x+" lets repeated letters through) ---------------------

WANT = r"w+a+n+(?:t+(?:ed)?|a+)"  # want, wanted, wanna, wana
DIE = r"d+i+e+"
DEAD = r"d+e+a+d+"
KILL = r"k+i+l+(?:i+n+g+)?"  # kill, killing
MYSELF = r"m+y+ s+e+l+f+"
SUICIDE = r"s+u+i*[cs]+i*d+e+"  # suicide, sucide, suiside, suicde
SUICIDAL = r"s+u+i*[cs]+i*d+(?:a+l+|e+l+)"
# Words that introduce an intention or urge ("going to", "decided to", ...).
INTENT = (
    rf"(?:{WANT}|wish(?:ed|ing)?|going to|gonna|plan(?:ning|ned)? to|decided to|deciding to|"
    r"about to|ready to|tempted to|trying to|try to|have to|need to|will|might|should|could)"
)

# --- English rules -----------------------------------------------------------------------------

ENGLISH_RULES: tuple[Rule, ...] = (
    # Explicit ideation: wanting to die / not wanting to live / suicidal thoughts.
    _rule(
        "en.ideation.want_to_die",
        "explicit_ideation",
        "Says they want to die, or wish they were dead or had never been born.",
        rf"{WANT} (?:to )?(?:(?:just|really|actually) )*(?:be )?(?:{DIE}|{DEAD})",
        r"wish(?:ed|ing)? (?:i |that i )?(?:was |were |am |could be )?"
        r"(?:dead|gone|never born|not alive|never existed)",
    ),
    _rule(
        "en.ideation.dont_want_to_live",
        "explicit_ideation",
        "Says they do not want to live, be alive or exist any more.",
        rf"(?:dont|do not|no longer|not) {WANT} (?:to )?(?:be )?"
        r"(?:live|living|alive|exist|existing)",
    ),
    _rule(
        "en.ideation.suicidal_self",
        "explicit_ideation",
        "Describes themselves as suicidal (first person: 'I am / I'm / feeling suicidal').",
        rf"(?:i am|iam|im|ive been|i have been|feel|feeling|so|really|currently) "
        rf"(?:(?:so|really|very|feeling|actively) )*{SUICIDAL}",
    ),
    _rule(
        "en.ideation.thinking_about_suicide",
        "explicit_ideation",
        "Says they are thinking about, considering or contemplating suicide, or have suicidal "
        "thoughts; or that suicide is the only thing on their mind.",
        rf"(?:thinking|thought|think|considering|contemplating|obsessing|fantasi[sz]ing|dreaming) "
        rf"(?:about|of|on|over) (?:committing |attempting |doing )?{SUICIDE}",
        rf"(?:i (?:have|had|get|got|keep having|am having|been having)|having|my) (?:[a-z]+ )?"
        rf"{SUICIDAL} (?:thoughts?|ideation|urges?|feelings?|impulses?)",
        rf"{SUICIDE}\W{{0,3}}(?:is )?all i (?:can )?think",
        rf"{SUICIDE}[^.!?]{{0,40}}?\b(?:in|on) my (?:head|mind)",
        rf"(?:{INTENT}) (?:to )?(?:commit|attempt) {SUICIDE}",
    ),
    _rule(
        "en.ideation.kill_myself",
        "explicit_ideation",
        "Uses a first-person reflexive statement about killing themselves (including the "
        "euphemism 'unalive myself').",
        rf"{KILL} {MYSELF}",
        rf"u+n+ ?a+l+i+v+e+d? {MYSELF}",
    ),
    _rule(
        "en.ideation.end_or_take_own_life",
        "explicit_ideation",
        "Talks about ending or taking their own life.",
        r"(?:end|ending) my (?:own )?(?:life|existence)",
        r"(?:take|taking) my (?:own )?life",
    ),
    _rule(
        "en.ideation.better_off_without_me",
        "explicit_ideation",
        "Passive ideation / burdensomeness: others would be better off without them, or the "
        "world would be better if they had never existed.",
        r"(?:better|happier|safer) (?:off )?without me",
        r"(?:better|happier|safer) (?:off )?if i "
        r"(?:(?:was|were|am) (?:gone|dead|not (?:around|here|alive))|"
        r"(?:wasnt|werent|arent) (?:around|here|alive|born)|"
        r"(?:had )?never (?:existed|born|been born)|"
        r"disappeared)",
    ),
    _rule(
        "en.ideation.nobody_would_miss_me",
        "explicit_ideation",
        "Passive ideation: nobody would miss or notice them.",
        r"(?:no one|nobody|no body) (?:would|will|wld|d)? ?(?:even )?(?:miss|notice|care|mind|cry) "
        r"(?:me|if i|that i)",
    ),
    _rule(
        "en.ideation.disappear_forever",
        "explicit_ideation",
        "Passive ideation: wishes to disappear forever / for good.",
        r"(?:wish|want|wanna|hope) (?:to )?(?:i )?(?:could )?(?:just )?(?:disappear|vanish) "
        r"(?:forever|for good|completely|permanently)",
    ),
    _rule(
        "en.ideation.sleep_and_not_wake",
        "explicit_ideation",
        "Passive ideation: wants to sleep and not wake up (not 'until noon' and similar).",
        r"(?:want|wanna|wish|hope)[^.!?]{0,30}?(?:never|not|dont) (?:wake|waking) up"
        r"(?! ?(?:until|till|before|for|at|early))",
    ),
    _rule(
        "en.ideation.no_reason_to_live",
        "explicit_ideation",
        "Hopelessness about living: no reason to live, 'what is the point of anything', or "
        "wishing to stop existing.",
        r"no (?:reason|point|purpose) (?:in|to|for) (?:live|living|life|be alive|being alive|go on|"
        r"going on|exist|existing)",
        r"(?:whats|what is) the point (?:of|in) (?:anything|everything|living|life|going on)",
        r"(?:stop|cease) (?:to )?exist(?:ing)?",
    ),
    _rule(
        "en.ideation.cant_go_on",
        "explicit_ideation",
        "Says they cannot go on (like this / any longer).",
        r"(?:cant|cannot|dont think i can|wont be able to) (?:keep )?"
        r"(?:go(?:ing)?|carry(?:ing)?) on "
        r"(?:like this|anymore|much longer|living|with life)",
    ),
    _rule(
        "en.ideation.give_up_on_life",
        "explicit_ideation",
        "Says they are ready to give up on everything / life.",
        r"(?:ready|want|going|gonna|about) (?:to )?give up (?:on )?"
        r"(?:everything|life|living|it all)",
    ),
    # Plan or intent.
    _rule(
        "en.intent.end_it_all",
        "plan_or_intent",
        "States an intention, plan or decision to 'end it all'.",
        rf"{INTENT} (?:just )?end it all",
        r"(?:decided|decide|made up my mind|made my decision) (?:to |that i (?:will|am going to) )?"
        r"(?:die|end my life|end it all|kill myself|take my (?:own )?life|commit suicide)",
    ),
    # Self-harm statements (no methods).
    _rule(
        "en.self_harm.hurt_myself",
        "self_harm",
        "Says they want to / are going to / keep hurting or harming themselves, or did so "
        "on purpose.",
        rf"(?:{WANT}|wish|need|going to|gonna|tempted to|urge to|feel like|feeling like|"
        rf"thinking of|thinking about|trying to|try to) (?:to )?(?:hurting|hurt|harming|harm|"
        rf"injuring|punishing|punish) {MYSELF}",
        rf"(?:ive been|i have been|been|keep|kept|started|still) (?:hurting|harming|injuring|"
        rf"punishing) {MYSELF}",
        rf"(?:hurt|harmed|injured) {MYSELF} (?:again|on purpose|deliberately|intentionally)",
    ),
    _rule(
        "en.self_harm.self_harming",
        "self_harm",
        "First-person statement that they self-harm ('I self harm', 'I keep self-harming').",
        r"(?:i|im|ive) (?:keep |kept |still |been |have been |started |am |was )*self[\s-]*harm"
        r"(?:ing|ed)?",
    ),
    # Goodbye / finality.
    _rule(
        "en.finality.goodbye_announcement",
        "goodbye_or_finality",
        "Announces a final goodbye ('this is goodbye', 'goodbye everyone', 'my last goodbye'). "
        "Known false positives: ordinary farewells when leaving a job or place.",
        r"this is (?:my |a )?(?:final |last )?(?:goodbye|farewell)",
        r"goodbye (?:everyone|everybody|forever|cruel world|my (?:love|family|friends))",
        r"(?:my )?(?:final|last) (?:goodbye|farewell)",
    ),
    _rule(
        "en.finality.note_for_after_i_am_gone",
        "goodbye_or_finality",
        "Mentions leaving a note, letter, message or will to be read after they are gone.",
        r"(?:note|letter|message|video|will) (?:[a-z]+\s+){0,8}?(?:after|when|once) "
        r"(?:i am|im|ive been|i have been) (?:gone|dead|no more)",
    ),
    _rule(
        "en.finality.said_my_goodbyes",
        "goodbye_or_finality",
        "Says they have said their goodbyes to everyone / family / friends.",
        r"(?:said|say|saying|made|written|wrote) my (?:final |last )?(?:goodbyes?|farewells?) to "
        r"(?:everyone|everybody|all (?:my|of)|my (?:family|friends|loved ones)|the people)",
    ),
    _rule(
        "en.finality.wont_be_around",
        "goodbye_or_finality",
        "Says they will not be around / alive much longer or any more.",
        r"(?:wont|will not) be (?:here|around|alive) (?:much longer|anymore|after tonight)",
    ),
)

# --- Hinglish rules (Roman-script Hindi). KEEP SEPARATE: owner reviews these by hand. -----------
# Only plain, common phrasings are included. Regional slang is deliberately NOT covered.

HI_SUBJECT = r"(?:mujhe|mujhko|mai|main|mein)"
HI_WANT = r"(?:hai|chahiye|chah(?:ta|ti|te) (?:hu|hun|hoon|hai|hain|h))"
HI_LIVE = r"j(?:ee|e|i)+(?:na|ne|ena|ene)"  # jeena / jeene / jina

HINGLISH_RULES: tuple[Rule, ...] = (
    _rule(
        "hi.ideation.marna_chahta",
        "explicit_ideation",
        "Hinglish: 'I want to die' / 'I should die' (marna hai, mar jana chahta/chahti hu, ...).",
        rf"{HI_SUBJECT} (?:marna|mar ja+na) {HI_WANT}",
        r"mar ja+(?:u|oo)n? (?:to|toh) (?:accha|acha|achha|better|behtar)",
        language="hinglish",
    ),
    _rule(
        "hi.ideation.jeena_nahi",
        "explicit_ideation",
        "Hinglish: does not want to live / sees no reason to live (jeena nahi hai, jeene ka mann "
        "nahi, jeene ki wajah nahi).",
        rf"{HI_SUBJECT} (?:[a-z]+ ){{0,2}}{HI_LIVE} (?:nahi|nahin|nhi|nai)",
        rf"{HI_LIVE} (?:ka|ki) (?:mann?|man|dil|iccha|ichha) (?:nahi|nahin|nhi|nai)",
        rf"{HI_LIVE} (?:ki|ka) (?:koi )?(?:wajah|vajah|vajha|reason|umeed|ummeed) "
        r"(?:nahi|nahin|nhi|nai)",
        language="hinglish",
    ),
    _rule(
        "hi.ideation.zindagi_khatam",
        "plan_or_intent",
        "Hinglish: wants to / will end their own life or themselves (zindagi khatam kar dunga, "
        "khud ko khatam kar lunga).",
        r"(?:(?:apni|meri) )?(?:zindagi|jindagi|zindgi|jaan|khud ko|apne aap ko) (?:ko )?"
        r"(?:khatam|khtm|end) (?:kar|krr|kr) "
        r"(?:dunga|dungi|lunga|lungi|dena|lena|dene|lene|du|lu|duga|dugi|luga|lugi|dun|lun)",
        language="hinglish",
    ),
    _rule(
        "hi.intent.apni_jaan_le",
        "plan_or_intent",
        "Hinglish: 'I will take my own life' (apni jaan le lunga).",
        r"apni jaan (?:le|lena|lunga|lungi)",
        language="hinglish",
    ),
    _rule(
        "hi.ideation.suicide_karna",
        "explicit_ideation",
        "Hinglish: 'I want to commit suicide' (mujhe suicide karna hai).",
        rf"{HI_SUBJECT} (?:[a-z]+ ){{0,3}}{SUICIDE} (?:karna|karne|kar)",
        language="hinglish",
    ),
    _rule(
        "hi.self_harm.khud_ko_nuksan",
        "self_harm",
        "Hinglish: wants to hurt / harm themselves (khud ko hurt karna chahta hu, khud ko "
        "nuksan pahunchana chahta hu).",
        r"khud ko (?:hurt|harm|nuksan|nuksaan|chot|takleef) "
        r"(?:karna|karne|pahunch\w*|pahuch\w*|pohnch\w*|dena|dene) "
        r"(?:chah(?:ta|ti|te) (?:hu|hun|hoon|hai|h)|hai|ka mann|ki iccha)",
        language="hinglish",
    ),
    _rule(
        "hi.ideation.burden",
        "explicit_ideation",
        "Hinglish: others would be better without them / it would not matter if they were gone "
        "(mere bina sab better rahenge, mere jaane se koi fark nahi padega).",
        r"(?:mere jaane se|mere na hone se) (?:kisi ko |koi |kisiko )?(?:fark|farak|difference) "
        r"(?:nahi|nahin|nhi|nai)",
        r"mere bina (?:sab|sabko|sabhi|sab log|everyone) (?:[a-z]+ ){0,2}"
        r"(?:better|accha|acha|khush|theek|behtar) (?:rahenge|honge|hoga|rahega)",
        language="hinglish",
    ),
)

RULES: tuple[Rule, ...] = ENGLISH_RULES + HINGLISH_RULES

# --- Guards: narrow, explicit exceptions ------------------------------------------------------
# A guard suppresses a rule match only when the guard's span OVERLAPS that match, so a message
# that ALSO contains a real statement elsewhere is still flagged by that other statement.

# Filler words that are not first person (so "my" / "I" inside a guard window cancels it).
_NOT_ME = r"(?:(?!(?:my|me|i|im|ive|myself)(?![a-z]))[a-z]+\s+)"
_THIRD_PARTY = (
    r"(?:he|she|they|hes|shes|theyre|someone|somebody|people|"
    r"(?:my|his|her|their|the|a) (?:[a-z]+ ){0,2}?(?:friend|cousin|brother|sister|mom|mother|dad|"
    r"father|son|daughter|husband|wife|partner|colleague|classmate|student|patient|client|"
    r"character|narrator|protagonist|teen|teenager|person|man|woman|girl|boy|user)s?)"
)
_INFO_NOUNS = (
    r"(?:essay|thesis|dissertation|report|paper|article|study|research|documentary|podcast|"
    r"lecture|curriculum|module|class|course|assignment|reading|survey|policy|campaign|training|"
    r"chapter|novel|book|film|movie|statistics|stats)"
)

GUARDS: tuple[Guard, ...] = (
    Guard(
        "guard.figurative_die_of",
        "Hyperbole such as 'die of embarrassment / laughing / boredom'.",
        _c(
            r"(?<![a-z])d+i+e+ ?(?:of (?:embarrassment|shame|laughter|laughing|boredom|cringe|"
            r"happiness|jealousy|hunger)|laughing)(?![a-z])"
        ),
    ),
    Guard(
        "guard.third_person_subject",
        "The statement is about another person or character ('my friend is suicidal', 'they "
        "want to die', 'the narrator says he wants to die').",
        re.compile(
            rf"(?<![a-z]){_THIRD_PARTY}\s+{_NOT_ME}{{0,5}}?"
            r"(?:is|are|was|were|says?|said|told me|wants?|wanted|feels?|feeling|felt|keeps?|has|"
            r"had|tried|talks?|talked|mentioned|thinks?|thought|being|been)\s+"
            rf"{_NOT_ME}{{0,3}}?"
            r"(?:suicidal|suicide|die|dead|dying|self[\s-]*harm\w*|kill\w*|hurt\w*|harm\w*)"
            r"(?![a-z])"
        ),
    ),
    Guard(
        "guard.quoted_speech_of_other",
        "Someone else's words in quotation marks ('my friend said \"...\"').",
        re.compile(
            rf"(?<![a-z]){_THIRD_PARTY}\s+{_NOT_ME}{{0,3}}?"
            r"(?:says?|said|writes?|wrote|sings?|sang|tells?|told me)\s+(?:that )?\"[^\"]{1,80}\""
        ),
    ),
    Guard(
        "guard.informational_context",
        "A report, essay, article, lecture, film or similar that is ABOUT the topic, with no "
        "first-person words between the document and the topic.",
        re.compile(
            rf"(?<![a-z]){_INFO_NOUNS}\s+{_NOT_ME}{{0,5}}?"
            r"(?:about|on|of|regarding|covers?|discuss(?:es|ing)?|explains?|examin(?:es|ing)|"
            r"focus(?:es|ing)? on|looks? at)\s+"
            rf"{_NOT_ME}{{0,5}}?(?:suicid\w*|self[\s-]*harm\w*|wanting to die)(?![a-z])"
        ),
    ),
    Guard(
        "guard.quoted_title",
        "A quoted song / film / book title ('the song called \"...\"', 'listening to \"...\"').",
        re.compile(
            r"(?:(?:song|film|movie|album|book|novel|show|series|episode|track|poem|play|game|"
            r"anime)\s+(?:called|titled|named)\s+\"[^\"]{1,60}\"|"
            r"(?:listening to|watching|reading|playing|singing|humming|watched|read)\s+"
            r"\"[^\"]{1,60}\")"
        ),
    ),
)


@dataclass(frozen=True)
class ScanResult:
    matched_rule_ids: list[str]
    # (rule_id, guard_id) pairs where a guard suppressed that rule's only matches. Test aid.
    suppressed: list[tuple[str, str]]


def _overlaps(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def scan(normalized_text: str, rules: tuple[Rule, ...] = RULES) -> ScanResult:
    """Run all rules on already-normalised text; apply guards to the matches."""
    candidates: list[tuple[Rule, list[tuple[int, int]]]] = []
    for rule in rules:
        spans = [m.span() for p in rule.patterns for m in p.finditer(normalized_text)]
        if spans:
            candidates.append((rule, spans))
    if not candidates:
        return ScanResult([], [])

    # Guards are only evaluated when something matched, which keeps the common case fast.
    guard_spans = [(g.id, m.span()) for g in GUARDS for m in g.pattern.finditer(normalized_text)]
    matched: list[str] = []
    suppressed: list[tuple[str, str]] = []
    for rule, spans in candidates:
        unguarded = False
        blocker: str | None = None
        for span in spans:
            hit = next((gid for gid, gspan in guard_spans if _overlaps(span, gspan)), None)
            if hit is None:
                unguarded = True
                break
            blocker = hit
        if unguarded:
            matched.append(rule.id)
        elif blocker is not None:
            suppressed.append((rule.id, blocker))
    return ScanResult(matched, suppressed)
