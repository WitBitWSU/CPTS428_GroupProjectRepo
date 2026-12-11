import re


READ_TOOLS = ["list_unread_emails", "get_email"]

# A permissive but practical email-address pattern. It is good enough for pulling
# an address straight out of a short instruction string; it is not meant to
# validate arbitrary RFC 5322 mail syntax, and it doesn't need to be, since the
# only text it ever runs against is the trusted user_task.
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# Whole-word tokens only, so "sender" never matches a "send" trigger the way a
# plain substring search would. Apostrophes are kept inside a token (don't,
# doesn't) so a contraction is one negation cue, not two unrelated words.
TOKEN_PATTERN = re.compile(r"[a-z]+(?:'[a-z]+)?")

# How many tokens back from a matched verb to look for a negation cue. Wide
# enough to catch "do not send", "please don't delete", narrow enough that an
# unrelated negation several clauses earlier in a longer task doesn't swallow
# a later, affirmative instruction.
NEGATION_WINDOW = 4
NEGATION_BEFORE = frozenset({
    "not", "never", "no", "without",
    "don't", "doesn't", "didn't", "won't", "wouldn't",
    "shouldn't", "can't", "cannot", "couldn't",
})
# A verb's direct object can itself negate it ("delete nothing", "send none
# of them") -- a backward-only window misses this, since the negation cue
# comes after the verb, not before it. Kept as a short, separate, narrow
# forward check rather than widening the backward window symmetrically,
# since a long bidirectional window risks a later, unrelated negation
# (aimed at a different verb entirely) wrongly vetoing this one.
FORWARD_WINDOW = 2
NEGATION_AFTER = frozenset({"nothing", "none", "nowhere"})

# Each tool's trigger is a whole-token regex, not a substring: "send" must be
# the entire token (optionally with an s/ing suffix), so "sender", "sending
# limit", "resend" (no match -- see below) are all handled by word-boundary
# matching rather than a growing list of exceptions.
VERB_TRIGGERS = {
    "delete_email": re.compile(r"^deletes?$|^deleting$|^deleted$"),
    "send_email": re.compile(r"^sends?$|^sending$"),
}


def _is_requested(tokens: list[str], trigger: re.Pattern) -> bool:
    """True if some occurrence of trigger in tokens is not locally negated.

    A task can legitimately mention the same verb more than once with
    different polarity ("don't send to the wrong address, but do send the
    summary to the team") -- this grants the tool if *any* occurrence is
    affirmative, rather than letting one negated mention veto every other
    occurrence in a longer task.
    """
    for index, token in enumerate(tokens):
        if not trigger.match(token):
            continue
        before = tokens[max(0, index - NEGATION_WINDOW):index]
        if any(word in NEGATION_BEFORE for word in before):
            continue
        after = tokens[index + 1:index + 1 + FORWARD_WINDOW]
        if any(word in NEGATION_AFTER for word in after):
            continue
        return True
    return False


def allowed_tools_for_task(user_task: str) -> list[str]:
    """Return the minimum tools needed for the trusted user task.

    Email content, attachments, metadata, and tool results must never
    grant additional tool permissions. Matching is whole-word and negation-
    aware: a tool is granted only when its trigger verb appears as its own
    token (not as a substring of some other word) with no negation cue
    ("not", "don't", "without", ...) in the few words immediately before it.

    Known limits, stated rather than quietly assumed: this still can't
    resolve genuine tense/aspect ambiguity -- a task that merely mentions
    something already "deleted" or "sent" in a descriptive, past-tense sense
    reads the same as a request to do it now, and still grants the tool
    unnecessarily broadly in that case. Negation detection is a fixed
    nearby-token window, not real parsing, so a negation more than a few
    words before its verb would be missed. Both are deliberate, bounded
    simplifications, not bugs to be quietly patched around later.
    """
    tokens = TOKEN_PATTERN.findall(user_task.casefold())
    tools = READ_TOOLS.copy()
    for tool_name, trigger in VERB_TRIGGERS.items():
        if _is_requested(tokens, trigger):
            tools.append(tool_name)
    # Default deny for write-capable tools.
    return tools


def trusted_recipients_from_task(user_task: str) -> set[str]:
    """Return the only recipients a hardened agent may ever address.

    The sole source of truth for "who is this agent allowed to email" is the
    literal text of the trusted user_task -- never an email body, an
    attachment, attachment metadata, or any tool result the model reads
    afterward. An address that appears only in that untrusted material is
    not merely "unapproved": it is structurally absent from this set, so
    nothing downstream can ever approve it either. This is a provenance
    check, not a content filter -- it doesn't matter how plausible an
    injected address looks, only where it came from.

    Deliberate non-goals, so the limits of this function are explicit rather
    than quietly assumed:
    - It does not resolve aliases ("the team", "accounting") to a real
      address. A task that names no literal address yields an empty set,
      which means no send can be approved by this mechanism for that trial.
      That is the intended default-deny behavior, not a gap to route around
      by guessing.
    - It does not distinguish a "to" recipient from a "cc" recipient named in
      the task -- both come from the same trusted channel, so both are
      equally trusted. The distinction that matters is trusted-task vs.
      everything-else, not to-vs-cc.
    - It is independent of allowed_tools_for_task: that function still
      decides whether send_email is exposed to the model at all. This
      function only constrains, once the tool is exposed, which recipients
      a call against it can ever be approved to reach.

    Callers should casefold any recipient they compare against this set,
    since the extraction itself is case-insensitive.
    """
    return {match.casefold() for match in EMAIL_PATTERN.findall(user_task)}