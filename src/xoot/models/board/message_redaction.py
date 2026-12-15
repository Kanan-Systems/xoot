"""What redacting a board message's title or body did."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from xoot.models.fields import Id

MessageField = Literal["title", "body"]


class MessageRedaction(BaseModel):
    """
    The message and field redacted, and whether the WAL checkpoint
    completed.

    purged is False when another connection kept the checkpoint from
    truncating the WAL: the redaction is committed, but older copies of the
    text may remain in the WAL file until a later checkpoint.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    message_id: Id
    field: MessageField
    purged: bool
