"""
Field types of the shared board.

A label is the name other conversations see and address ("backend"), so it
has an alias's shape. A session is the token a conversation is found again
by: Claude Code's session id (a UUID) or one xoot hands out, never free text.
Message titles are short because the unread notice and lists show them.
"""

from typing import Annotated

from pydantic import AfterValidator, StringConstraints

from xoot.models.fields import Slug, reject_nul

MESSAGE_TITLE_MAX = 120
MESSAGE_BODY_MAX = 8192
REASON_MAX = 2000

SeatLabel = Slug
Session = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{8,128}$")]
MessageTitle = Annotated[
    str,
    StringConstraints(min_length=1, max_length=MESSAGE_TITLE_MAX),
    AfterValidator(reject_nul),
]
MessageBody = Annotated[
    str, StringConstraints(max_length=MESSAGE_BODY_MAX), AfterValidator(reject_nul)
]
Reason = Annotated[
    str,
    StringConstraints(min_length=1, max_length=REASON_MAX),
    AfterValidator(reject_nul),
]
