"""Link check for the message checker (Proving You're Human).

Only string parsing and a local ONNX model are used. A submitted URL is never
opened, fetched, resolved or visited.
"""

from api.messages_checker.service import check
from api.messages_checker.url_parser import InvalidUrlError
from api.messages_checker.version import VERSION

__all__ = ["check", "InvalidUrlError", "VERSION"]
