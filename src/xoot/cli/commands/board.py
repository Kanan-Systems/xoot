"""`xoot board redact`: clear a board message's title or body."""

import argparse

from xoot.cli import exit_codes
from xoot.cli.commands.common import USER, project_of
from xoot.cli.commands.redact import PURGE_HINT
from xoot.cli.console import Console
from xoot.models.board.message_redaction import MessageRedaction
from xoot.services.board_redaction import redact_message
from xoot.store.store import Store


def run_redact(args: argparse.Namespace, store: Store, console: Console) -> int:
    """
    Redact the FIELD of board message MESSAGE_ID, after confirmation.

    The prompt names the message id and the field, never the content.

    Args:
        - args (argparse.Namespace): the message id, the field, --project and
          --yes.
        - store (Store): the database.
        - console (Console): output and the confirmation prompt.

    Returns:
        - code (int): OK, or UNAVAILABLE when the purge did not complete.

    Raises:
        - NotFoundError: no such message in the project.
        - ProjectResolutionError: the project could not be found.
        - RedactionError: the field is empty.
        - ConfirmationError: the redaction was not confirmed.
    """
    project, _ = project_of(args, store)
    console.confirm(
        [
            f"redact the {args.field} of board message #{args.message} "
            f"in project {project.key_prefix}",
            "the text is overwritten; this cannot be undone",
        ],
        args.yes,
    )
    result = redact_message(store, project.id, args.message, args.field, USER)
    console.result(result, render_message_redaction)
    if not result.purged:
        console.warn(PURGE_HINT)
        return exit_codes.UNAVAILABLE
    return exit_codes.OK


def render_message_redaction(result: MessageRedaction) -> str:
    """
    Render a message redaction without any content.

    Args:
        - result (MessageRedaction): the redaction.

    Returns:
        - text (str): what was redacted.
    """
    return f"redacted {result.field} of board message #{result.message_id}"
