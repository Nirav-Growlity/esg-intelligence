"""The product's own agent (ADR 0037): it proposes through the same queue as outside agents, but
has no OAuth client. Outside client ids are URLs, so none can take this one."""

from typing import Final

DOCUMENTS_CLIENT: Final = "esgtech:documents"
# Where its files are kept. One serves every entry read from it, so only the reader removes it.
DOCUMENTS_FOLDER: Final = "documents"
NAMES: Final[dict[str, str]] = {DOCUMENTS_CLIENT: "Document reader"}
