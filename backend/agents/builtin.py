"""The product's own agents (ADRs 0037 and 0038): they propose through the same queue as outside
agents, but have no OAuth client. Outside client ids are URLs, so none can take these."""

from typing import Final

DOCUMENTS_CLIENT: Final = "esgtech:documents"
ASSISTANT_CLIENT: Final = "esgtech:assistant"
# Where its files are kept. One serves every entry read from it, so only the reader removes it.
DOCUMENTS_FOLDER: Final = "documents"
NAMES: Final[dict[str, str]] = {DOCUMENTS_CLIENT: "Document reader", ASSISTANT_CLIENT: "Assistant"}
