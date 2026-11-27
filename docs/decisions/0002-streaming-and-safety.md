# 0002: Token streaming vs. output safety check

Status: **undecided** - to be resolved in the safety step (SRS Pillar A).

## The conflict

SRS section 3, step 8 says Safety Layer 3 validates the generated reply *before it
is finalized*, and failures are replaced with a safe fallback. SRS FR-PERF-3 and
FR-CHAT-1 say the reply is streamed token by token. If tokens are sent to the user
as they are generated, harmful text may already be on screen by the time a check
can run on the full reply.

## Options

1. **Buffer, then stream.** Generate the full reply server-side, run the check, then
   stream the approved text to the client. Safe, but time-to-first-token becomes the
   whole generation time (conflicts with NFR-2, TTFT under 1.5 s).
2. **Per-chunk checking.** Check each chunk (or a sliding window) as it is produced
   and stop the stream if a check fails. Keeps low TTFT, but the check sees partial
   context, and text already sent cannot be taken back; the client would need a
   "retract and replace" event.
3. **Hybrid** (not yet evaluated): stream after Layers 1 and 2 pass on the *input*,
   with per-chunk checks, and a full-reply check at the end that can retract.

## Current state

Step 1 has **no safety layers**, so tokens stream straight through. The decision is
deferred; do not treat any option above as chosen.
