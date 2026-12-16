"""Pure validation of bounded local file-content field declarations (UTF-8 text or Base64 documents).

This metadata describes a browser input only. Domain commands must independently
validate their payloads; a valid declaration grants no upload or write permission.
Fields without a fileContent declaration retain their existing behavior.
"""
from __future__ import annotations

from typing import Any

MAX_FILE_CONTENT_BYTES = 1_048_576
MAX_BINARY_FILE_CONTENT_BYTES = 10_485_760
_KEYS = frozenset({"encoding", "maxBytes", "accept"})
#: Kodierung -> (erlaubte Endungen, Obergrenze); Binaerdateien kommen als Base64 und werden vom Browser an ihrer
#: Signatur erkannt, der Fachweg prueft sie erneut.
_VARIANTEN = {
    "utf-8": (frozenset({".csv", ".txt"}), MAX_FILE_CONTENT_BYTES),
    "base64": (frozenset({".pdf", ".xlsx"}), MAX_BINARY_FILE_CONTENT_BYTES),
}


def _objects(value: Any):
    """Visit every JSON object, including nested action and table inputs."""
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _objects(child)
    elif isinstance(value, list):
        for child in value:
            yield from _objects(child)


def validate_file_content_contracts(definition: Any) -> list[str]:
    """Reject malformed declarations without modifying their containing metadata."""
    violations: list[str] = []
    for node in _objects(definition):
        if "fileContent" not in node:
            continue
        contract = node["fileContent"]
        variante = (_VARIANTEN.get(contract["encoding"]) if isinstance(contract, dict)
                    and isinstance(contract.get("encoding"), str) else None)
        valid = (
            node.get("type") == "file"
            and variante is not None
            and set(contract) == _KEYS
            and type(contract["maxBytes"]) is int
            and 1 <= contract["maxBytes"] <= variante[1]
            and isinstance(contract["accept"], list)
            and 1 <= len(contract["accept"]) <= len(variante[0])
            and all(isinstance(item, str) and item in variante[0] for item in contract["accept"])
            and len(set(item for item in contract["accept"] if isinstance(item, str))) == len(contract["accept"])
        )
        if not valid:
            violations.append("fileContent is invalid")
    return violations
