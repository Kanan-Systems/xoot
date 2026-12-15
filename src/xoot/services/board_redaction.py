"""
User-only redaction of board messages.

A message is its own record: the board writes no events, so there is no
history to scrub. The field becomes "[redacted]" in one transaction, and the
WAL checkpoint that follows, with secure_delete on every connection, takes
the old text out of the files, not just out of the row. Relation reasons
need no redaction of their own: relating the same goals again replaces the
reason in place.
"""

from xoot.exceptions.not_found_error import NotFoundError
from xoot.exceptions.redaction_error import RedactionError
from xoot.models.board.message_redaction import MessageField, MessageRedaction
from xoot.models.event.actor import Actor
from xoot.models.event.actor_kind import ActorKind
from xoot.repositories.board import message_db
from xoot.services.id_checks import check_id
from xoot.services.redaction_service import REDACTED
from xoot.store.store import Store


def redact_message(
    store: Store, project_id: int, message_id: int, field: MessageField, actor: Actor
) -> MessageRedaction:
    """
    Replace a board message's title or body with "[redacted]".

    Args:
        - store (Store): the database.
        - project_id (int): the project.
        - message_id (int): the message.
        - field (MessageField): title or body.
        - actor (Actor): who redacts; must be the user.

    Returns:
        - result (MessageRedaction): what was redacted, and whether the WAL
          checkpoint completed.

    Raises:
        - InvalidIdError: an id is not an int id.
        - RedactionError: the actor is not the user, or the field is empty.
        - NotFoundError: no such message in the project.
    """
    check_id("project_id", project_id)
    check_id("message_id", message_id)
    if actor.kind is not ActorKind.USER:
        raise RedactionError(f"only the user may redact, not {actor.kind}")
    with store.write() as conn:
        message = message_db.get(conn, project_id, message_id)
        if message is None:
            raise NotFoundError("board message", message_id)
        if not getattr(message, field):
            raise RedactionError(f"board message {message_id} has no {field} to redact")
        message_db.set_text(conn, project_id, message_id, field, REDACTED)
    return MessageRedaction(
        message_id=message_id, field=field, purged=store.checkpoint()
    )
