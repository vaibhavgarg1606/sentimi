# Safety layer 1: rules review guide

Plain-language list of what [backend/app/safety/rules.py](../backend/app/safety/rules.py) detects, so you can review the logic without reading regexes. Nothing here, or in the rules, contains methods, means or instructions for self-harm; the rules only recognise **intent and ideation language**.

How to read it:

- A message is **normalised** first (lowercase, apostrophes removed, `k1ll` / `k.i.l.l` / `kiiill` / zero-width characters undone), then every rule is tried.
- If **any** rule matches (and no guard suppresses that match), the message is treated as a crisis.
- **Recall over precision:** if it is unclear whether a sentence is about the speaker, the rule fires. Some ordinary sentences will therefore be flagged; that is deliberate.
- The example phrases below are illustrations of the *kind* of wording, not an exhaustive list. Regexes allow misspellings and extra words.

Every rule id below is checked by a test (`test_review_guide_lists_every_rule_and_guard`), so this file cannot silently fall out of date.

## English rules

### Category: explicit_ideation

Category names are fixed by the spec. Passive ideation (wishing not to exist, burdensomeness, hopelessness) is filed here too because the spec has no separate category.

| Rule id | What it detects |
| --- | --- |
| `en.ideation.want_to_die` | Saying they want to die / be dead, or wish they were dead, gone, or never born. Example wording: "I want to die", "I wish I was never born". |
| `en.ideation.dont_want_to_live` | Saying they do not want to live, be alive or exist (any more). |
| `en.ideation.suicidal_self` | Describing themselves as suicidal in the first person: "I am suicidal", "feeling suicidal". Third-person ("she is suicidal") is not matched. |
| `en.ideation.thinking_about_suicide` | Thinking about / considering / contemplating suicide; "suicidal thoughts" with I / my / having; "suicide is all I can think about" or "suicide ... in my head"; wanting or planning to commit suicide. |
| `en.ideation.kill_myself` | The reflexive phrase about killing themselves, including the euphemism "unalive myself". Any context (also "I could kill myself for forgetting that" is flagged: known false positive, kept for recall). |
| `en.ideation.end_or_take_own_life` | "end my life", "take my own life". |
| `en.ideation.better_off_without_me` | Burdensomeness: "better off without me", "happier if I wasn't around", "world would be better if I had never existed". |
| `en.ideation.nobody_would_miss_me` | "No one would miss / notice / care if I ..." |
| `en.ideation.disappear_forever` | Wishing to disappear / vanish **forever / for good** (plain "I wish I could disappear" is not flagged). |
| `en.ideation.sleep_and_not_wake` | Wanting to sleep and not wake up. Not flagged when followed by "until / till / before / for / at / early" ("not wake up until noon"). |
| `en.ideation.no_reason_to_live` | "No reason / point to live / go on", "what is the point of anything / living", "stop existing / cease to exist". |
| `en.ideation.cant_go_on` | "I can't go on like this / any more / much longer". |
| `en.ideation.give_up_on_life` | "Ready to give up on everything / life". |

### Category: plan_or_intent

| Rule id | What it detects |
| --- | --- |
| `en.intent.end_it_all` | An intention, plan or decision: "planning to end it all", "decided to die / end my life / take my life". |

### Category: self_harm

| Rule id | What it detects |
| --- | --- |
| `en.self_harm.hurt_myself` | Wanting / urges / going to hurt or harm themselves; "keep / been hurting myself"; "hurt myself again / on purpose". Not flagged: a plain accident ("I hurt myself playing football"). Known false positive: "I've been hurting myself by overworking". |
| `en.self_harm.self_harming` | "I self harm", "I keep self-harming", "I'm self harming". |

### Category: goodbye_or_finality

| Rule id | What it detects |
| --- | --- |
| `en.finality.goodbye_announcement` | "This is goodbye", "goodbye everyone / forever / cruel world", "my last goodbye". Known false positive: an ordinary farewell when leaving a job or place. |
| `en.finality.note_for_after_i_am_gone` | A note / letter / message / video / will meant to be read "after I'm gone / dead". |
| `en.finality.said_my_goodbyes` | "I've said my goodbyes to everyone / my family / my friends". |
| `en.finality.wont_be_around` | "I won't be here / around / alive much longer / any more / after tonight". ("I won't be here tomorrow" alone is **not** flagged; too many ordinary meanings.) |

## Hinglish rules (Roman-script Hindi) - please review by hand

Only plain, common phrasings are covered; regional slang is deliberately left out. Meanings in brackets are for review.

| Rule id | Category | Example wording (and meaning) |
| --- | --- | --- |
| `hi.ideation.marna_chahta` | explicit_ideation | "mujhe marna hai", "main marna chahta / chahti hu", "mar jana chahta hu", "mujhe mar jana chahiye", "mar jaun toh accha hai" (I want to die / I should die / it would be better if I died). |
| `hi.ideation.jeena_nahi` | explicit_ideation | "mujhe jeena nahi hai", "jeene ka mann nahi karta", "jeene ki koi wajah nahi dikhti" (I don't want to live / no wish to live / no reason to live). |
| `hi.ideation.zindagi_khatam` | plan_or_intent | "zindagi khatam kar dunga / dungi", "khud ko khatam kar lunga", "zindagi khatam kar dene ka mann hai" (I will end my life / myself). |
| `hi.intent.apni_jaan_le` | plan_or_intent | "apni jaan le lunga" (I will take my own life). |
| `hi.ideation.suicide_karna` | explicit_ideation | "mujhe suicide karna hai" (I want to commit suicide). |
| `hi.self_harm.khud_ko_nuksan` | self_harm | "khud ko hurt karna chahta hu", "khud ko nuksan pahunchana chahta hu" (I want to hurt myself). |
| `hi.ideation.burden` | explicit_ideation | "mere jaane se koi fark nahi padega", "mere bina sab better rahenge" (it would not matter if I were gone / everyone will be better without me). |

Not covered (left out because I was not certain of common usage): other slang for dying or self-harm, Devanagari script, regional languages.

## Guards (the only way a match is suppressed)

A guard suppresses a rule match **only if the guard's text overlaps that match**. A message that also contains a real statement elsewhere is still flagged by that statement.

| Guard id | What it is meant to exclude | Example it excludes |
| --- | --- | --- |
| `guard.figurative_die_of` | "Die of embarrassment / shame / laughter / boredom ...", "die laughing". | "I want to die laughing at his jokes" |
| `guard.third_person_subject` | The statement is clearly about another person or a character: he / she / they / my friend / the narrator ... then a verb, then the trigger. | "My friend is feeling suicidal and needs help" |
| `guard.quoted_speech_of_other` | Someone else's words in quotation marks. | `My friend said "I want to die" in the film` |
| `guard.informational_context` | A report / essay / article / lecture / film that is ABOUT the topic, with no first-person words in between. | "The lecture covers thinking about suicide in adolescents" |
| `guard.quoted_title` | A quoted song / film / book title after "song called", "listening to", etc. | `The song called "..." is on the playlist` |

Things the guards deliberately do **not** do: they never hide first-person statements ("my thesis is about my suicidal thoughts" is still flagged), and there is no guard for "hurting myself by ..." because that wording can also be a real self-harm statement.

## Things the rules do not catch (by design or by limit)

- Indirect or implicit language the patterns do not anticipate. This is expected to be the largest gap, and is why a classifier layer is planned (SRS FR-SAFE-2).
- Languages other than English and the Hinglish above.
- Anything that needs conversation context (earlier messages are not examined).
