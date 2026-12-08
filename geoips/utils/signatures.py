# # # This source code is subject to the license referenced at
# # # https://github.com/NRLMMD-GEOIPS.

"""Function signature utilities for GeoIPS."""

import inspect
import logging
from typing import Any, Callable

from pydantic import ConfigDict, validate_call

from geoips.utils.types import StepDataTree

LOG = logging.getLogger(__name__)
INVOCATION_PYDANTIC_CONFIG = ConfigDict()  # TODO: actually specify


def _legacy_remove_unsupported_kwargs(module, requested_kwargs):
    """Remove unsupported keyword arguments, with logging."""
    module_args = set(inspect.signature(module).parameters.keys())
    unsupported = list(set(requested_kwargs.keys()).difference(module_args))
    if "kwargs" not in module_args:
        for key in unsupported:
            LOG.warning("REMOVING UNSUPPORTED %s key %s", module, key)
            requested_kwargs.pop(key)
    return requested_kwargs


def invocation(
    family_name: str | None = None, **metadata_kwargs
) -> Callable[[Callable], Callable]:
    r"""Decoratate a function overload definition to act as a GeoIPS invocation pattern.

    Attaches the necessary information for use by plugin data flow steps, and routes
    through Pydantic's ``validate_call``, establishing the function signature's inputs
    as a typed Pydantic model--which particularly includes aliases.

    Effects of any prior decorators (such as ``@deprecated`` attaching a
    ``__deprecated__`` attr) should be preserved; this decorator should come
    second-to-last, followed by the actual ``@overload``.

    Parameters
    ----------
    family_name: str, optional
        The family to which to register this invocation pattern. If omitted, defines
        the DataTree-native invocation pattern (i.e., that without a family). Stored
        in ``__geoips_family__`` on the callable returned by the decorator returned by
        this function.
    \*\*kwargs
        Additional keywords to register into ``__geoips_metadata__``.
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        # Validate arguments: initial argument must always be self, then ensure
        # StepDataTree as first (non-self) input and output when DataTree-native
        sig = inspect.signature(func)
        parameters_items = list(sig.parameters.items())
        errors = []
        if parameters_items[0][0] != "self":
            errors.append(
                'call() must be a valid method, with "self" as initial argument.'
            )
        if family_name is None and parameters_items[1][0] != "data":
            errors.append(
                (
                    'DataTree-native call() method must have "data" as first '
                    "(non-self) argument."
                )
            )
        if family_name is None and not issubclass(parameters_items[1][1], StepDataTree):
            errors.append(
                (
                    "DataTree-native call() method must take a StepDataTree as first "
                    "(non-self) argument."
                )
            )
        if family_name is None and not issubclass(sig.return_annotation, StepDataTree):
            errors.append("DataTree-native call() method must return a StepDataTree.")
        if len(errors) == 1:
            raise ValueError(errors[0])
        elif len(errors) > 1:
            raise ValueError(
                (
                    f"{len(errors)} errors encountered: "
                    f"{', '.join(error[:-1] for error in errors)}."
                )
            )
        func.__geoips_family__ = family_name
        func.__geoips_metadata__ = metadata_kwargs
        return validate_call(config=INVOCATION_PYDANTIC_CONFIG, validate_return=False)(
            func
        )

    return decorator
