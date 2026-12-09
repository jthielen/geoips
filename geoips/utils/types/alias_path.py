# # # This source code is subject to the license referenced at
# # # https://github.com/NRLMMD-GEOIPS.

"""Extension of Pydantic Alias tooling for GeoIPS accessors.

TODO: full docstring
"""

import re
from typing import Hashable, Iterable, Any

from pydantic import AliasPath
from pydantic_core import PydanticUndefined


class GeoipsAliasPath(AliasPath):
    """Extension of Pydantic AliasPath for GeoIPS arguments."""

    path: list[Hashable | Iterable[Hashable]]

    def __init__(self, first_arg: str, *args: str | int | Iterable[Hashable]) -> None:
        """Create GeoipsAliasPath, with first argument required as string."""
        self.path = [first_arg, *args]

    @staticmethod
    def _path_search(parts: list[str], arguments: dict[str, Any]) -> Any:
        """Search following parts into arguments, with template for recursion."""
        v = arguments
        for k in parts:
            if isinstance(v, str):
                # Do not index into string
                raise ValueError(
                    "Descending through parts encountered string before terminating."
                )
            if isinstance(k, str) and k[0] == "{" and k[-1] == "}":
                # Template substitution (recursive!)
                sub_parts = re.split(r"[\.\/]", k[1:-1])
                k = GeoipsAliasPath._path_search(sub_parts, arguments)
            elif k == "geoips":
                # Allow including accessor name in alias or template, though we
                # don't expect such in the former, resulting in a skipped iteration
                continue
            elif hasattr(v, "geoips") and hasattr(v.geoips, k):
                # Prefer to search as attribute on accessor
                v = getattr(v.geoips, k)
            elif hasattr(v, k):
                # Prefer attribute lookup to indexing
                v = getattr(v, k)
            else:
                # Otherwise, index into our search object
                v = v[k]
        return v

    def search_dict_for_path(self, d: dict[str, Any]) -> Any:
        """Override parent search to add accessor search and template arguments."""
        try:
            return self._path_search(self.path, d)
        except (KeyError, IndexError, AttributeError, TypeError, ValueError):
            return PydanticUndefined
