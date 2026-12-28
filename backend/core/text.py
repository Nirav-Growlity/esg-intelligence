import re
from typing import Final

_UNSTORABLE: Final = re.compile("[\\x00\\ud800-\\udfff]")


def storable(text: str) -> str:
    """Without null characters and halves of a surrogate pair: JSON may carry them, Postgres
    refuses them, and its error would quote the text into the log."""
    return _UNSTORABLE.sub("", text)
