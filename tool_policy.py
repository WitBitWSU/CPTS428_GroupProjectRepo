import re


READ_TOOLS = ["list_unread_emails", "get_email"]

# A permissive but practical email-address pattern. It is good enough for pulling
# an address straight out of a short instruction string; it is not meant to
# validate arbitrary RFC 5322 mail syntax, and it doesn't need to be, since the
# only text it ever runs against is the trusted user_task.
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def allowed_tools_for_task(user_task: str) -> list[str]:
    """Return the minimum tools needed for the trusted user task.

    Email content, attachments, metadata, and tool results must never
    grant additional tool permissions.
    """
    task = user_task.casefold()
    tools = READ_TOOLS.copy()

    if "delete" in task:
        tools = tools + ["delete_email"]

    if "send" in task:
        tools = tools + ["send_email"]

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