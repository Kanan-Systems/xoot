"""How one goal bears on another."""

from enum import StrEnum


class RelationKind(StrEnum):
    """
    Read from the first goal: it depends on, blocks, shares a contract with
    (an API, a schema, a file format), or is otherwise related to the second.
    """

    DEPENDS_ON = "depends_on"
    BLOCKS = "blocks"
    SHARES_CONTRACT = "shares_contract"
    RELATED = "related"
