# # # This source code is subject to the license referenced at
# # # https://github.com/NRLMMD-GEOIPS.

"""Implements a base class for class-based plugins.

The base class implemented here would expose the call signature of the child plugin
class as `__call__()` while also providing hooks for pre- and post-processing.

The hooks are available as `_pre_call()` and `_post_call()`. They should be used to
implement common functionality that all plugins of this type should possess but which we
don't want developers to need to implement. They are intended to be extended but not
overridden by the child plugin-type class (e.g. BaseReaderPlugin), to provide any input
argument and output result processing that the typed call signature invocation-overloads
cannot provide.

The positional and keyword arguments a child plugin-type class accepts should be defined
in overloaded signatures of the `call()` method decorated by GeoIPS's `@invocation`.
These can vary per-family (with family name given as input to the `@invocation`
decorator), and can be deprecated on a family-by-family basis (with the `@deprecated`
decorator). Arguments can be aliased to canonical invocation arguments using Pydantic
validation aliases; a preconfigured collection of annotated alias types can be found
in `geoips.utils.types.aliases`.

The `call()` method must be overridden on the actual plugin class. It should provide
the data processing for the plugin. `__call__()`'s signature will be identical to that
of `call()` except that `call()` should not accept `**kwargs` (all keyword arguments
should be defined directly in the signature).

`__call__()` must not be overridden in any subclass of `BaseClassPlugin`.

TODO: Future work should extend typing annotations beyond the invocation-overloads to
help make this class and its children interact with IDE, static analysis tools, and
other type checkers correctly. (Earlier work raised some confusion the effects of
ParamSpec, TypeVar, Generic, and other utilities for flexible typing support, and so
their use was deferred. If this continues to be deferred past the point GeoIPS's minimum
supported Python version becomes 3.12, PEP 695 style annotations may make this easier.)
"""

from __future__ import annotations

import functools
import inspect
import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Callable, get_overloads

import xarray as xr

from geoips import interfaces

LOG = logging.getLogger(__name__)

# P = ParamSpec("P")
# R = TypeVar("R")


def valid_str_attr(cls, attr_name: str):
    """Check that the given attribute is a non-empty string."""
    attr_value = getattr(cls, attr_name, None)
    if not isinstance(attr_value, str):
        raise TypeError(f"{cls.__name__}.{attr_name} must be a string")
    if not attr_value:
        raise ValueError(f"{cls.__name__}.{attr_name} cannot be empty")


# class BaseClassPlugin(Generic[P, R], ABC):
class BaseClassPlugin(ABC):
    """The base class for GeoIPS class-based plugins.

    All plugins are required to carry the following class attributes:

    - interface: The interface type the plugin belongs to (e.g. 'readers', 'products').
      This is typically provided by the interface-level plugin class and not the
      individual plugin class.
    - family: The family name of the plugin. This should be defined by the plugin class.
      Set to ``None`` if this is a fully DataTree-native plugin.
    - name: The specific name of the plugin. This should be defined by the plugin class.

    Subclasses of this base class must also implement the following methods:

    - call(): The main method that performs the plugin's functionality. This method
      should be implemented by the plugin class.
    - _pre_call(): A hook method that can be extended to preprocess data before
      calling the main call() method. This method should accept the same arguments as
      call() via `*args` and `**kwargs` and must return a tuple of args and kwargs to be
      passed directly to call(). Invalid input processing may occur if subclass
      implementations of _pre_call() do not call the parent's _pre_call(), as the
      BaseClassPlugin handles invocation mapping in the OBP. This should typically be
      implemented by the interface-level plugin class rather than final plugin classes.
    - _post_call(): A hook method that can be extended to post-process data after
      calling the main call() method. This method should accept the following arguments,
      as defined in `BaseClassPlugin._post_call()`: `result` (the output of `call()`),
      `pre_call_attrs` (the attrs of `data` prior to any pre-processing),
      `pre_call_args` (the tuple of args output from `_pre_call()`), and
      `pre_call_kwargs` (the dict of kwargs output from `_pre_call()`). (The flag
      `_obp_initiated` is also provided for supporting non-OBP invocations of the
      plugin.) It must return the post-processed plugin output as a valid StepDataTree
      (a DataTree or DataTreeDitto following the OBP step tree contract) if OBP
      initiated. Invalid output processing may occur if subclass implementations of
      _post_call() do not call the parent's _post_call(), as the BaseClassPlugin handles
      invocation mapping in the OBP. This should typically be implemented by the
      interface-level plugin class rather than final plugin classes.

    The purpose of `_pre_call()` and `_post_call()` is to allow for common
    functionality that all plugins of a certain type should possess, without requiring
    developers to implement this functionality in every plugin class. Initially, this
    will be used to convert inputs from DataTree to other formats and back to DataTree
    after processing, but it could be used for other common tasks as well.
    """

    # If set to True, this is considered a DataTree-native plugin that solely supports
    # OBP. False means this is a legacy plugin that requires compability shims for OBP
    # usage; in such a case, family controls the compatibility behavior according to the
    # invocation-overloads defined on the interface-level plugin class (or custom
    # overrides thereof in child classes).
    data_tree = False
    required_attributes = ["interface", "family", "name"]

    @classmethod
    def get_invocation(cls, family: str | None) -> Callable:
        """Search the invocation-overloads for this plugin's call(), following MRO.

        Parameters
        ----------
        family: str, optional
            Family name to search for. If not set, return the canonical DataTree-native
            invocation-overload.
        """
        for this_cls in cls.mro():
            if not hasattr(this_cls, "call"):
                # skip early if no call method defined
                continue
            overloads = get_overloads(this_cls.call)
            for this_overload in overloads:
                if not hasattr(this_overload, "__geoips_family__"):
                    # not an invocation overload, so skip
                    continue
                if this_overload.__geoips_family__ == family:
                    return this_overload
        # if the search did not find anything, error out
        raise ValueError(
            f'No invocation-overload found for family "{family}" in {cls} or its '
            "parent classes."
        )

    def _check_interface_attribute(cls):
        """Check the validity of the 'interface' attribute.

        Checks to be sure that the interface attribute is a non-empty string and that it
        is a known plugin interface.
        """
        valid_str_attr(cls, "interface")
        if cls.interface not in interfaces.list_available_interfaces()["class_based"]:
            raise ValueError(
                f"{cls.__name__}.interface '{cls.interface}' is not a known plugin "
                "interface"
            )

    def _check_family_attribute(cls):
        """Check the validity of the 'family' attribute."""
        if cls.getattr("family", None) is None and cls.getattr("data_tree", False):
            pass
        valid_str_attr(cls, "family")

    def _check_name_attribute(cls):
        """Check the validity of the 'name' attribute."""
        valid_str_attr(cls, "name")

    @abstractmethod
    # def call(self, *args: P.args, **kwargs: P.kwargs) -> R:
    def call(self, *args, **kwargs):
        """Callable method to be implemented by the plugin class."""
        pass

    # hooks are intentionally loose; document their accepted kwargs
    # def _pre_call(self, data: R, *args, **kwargs) -> R:
    def _pre_call(self, data=None, *args, _obp_initiated=False, **kwargs):
        """Preprocess the data before calling the main plugin method.

        For legacy plugins (those with a ``family``) this hook:

        - Finds the invocation signature for this family and prepares the call inputs
          accordingly (which can include type conversions and alias lookups), if
          initiated by OBP.
        - Unwraps any ``DataTree``/``DataTreeDitto`` ``data`` arguments to the native
          object, and passes other positional/keyword arguments unchanged, if not
          initiated by OBP.

        With DataTree-native plugins (``family=None``) arguments pass through unchanged.

        Parameters
        ----------
        data : R, optional
            The input data for the plugin.
        _obp_initiated : bool, optional
            Whether or not this plugin is being called via order-based processing.
            Defaults to False (legacy).

        Returns
        -------
        args, kwargs
            Tuple of the positional arguments (as a tuple, with data always as first
            argument) and keyword arguments (as a dict) to pass to this plugin's
            ``call()`` method.
        """
        if _obp_initiated and self.family is not None:
            # Use OBP invocation for legacy family
            this_invocation = type(self).get_invocation(self.family)
            return data.geoips.prepare_inputs(this_invocation, *args, **kwargs)
        else:
            # Unwrap DataTree/DataTreeDitto for legacy plugins, otherwise pass through
            if self.family is not None and isinstance(data, xr.DataTree):
                data = data.geoips.unwrap_for_legacy(logger=LOG)
            return (data, *args), kwargs

    # def _post_call(self, data: R, *args, **kwargs) -> R:
    def _post_call(
        self,
        result=None,
        pre_call_attrs=None,
        pre_call_args=None,
        pre_call_kwargs=None,
        _obp_initiated=False,
    ):
        """Post-process the data after calling the main plugin method.

        For legacy plugins (those with a ``family``) initiated by OBP, calls the
        DataTree accessor's ``wrap_from_legacy()`` method with the family's invocation's
        return type, re-injecting ``_pre_call_attrs`` if required. If not initiated by
        OBP, return the result unchanged.

        With DataTree-native plugins (``family=None``) arguments pass through unchanged.

        Parameters
        ----------
        result : R, optional
            The output data from the plugin.
        _obp_initiated : bool, optional
            Whether or not this plugin is being called via order-based processing.
            Defaults to False (legacy).
        _pre_call_attrs : dict or None
            Upstream metadata captured *before* ``_pre_call`` converted the input.
            Re-applied after family output conversion so rebuild-from-scratch converters
            (``numpy_to_dataset``, …) do not lose metadata such as ``source_name`` or
            ``start_datetime``. Injected by ``_invoke``.

        Returns
        -------
        data
            The processed data.

        Notes
        -----
        TODO: ensure updated docstring
        """
        if _obp_initiated and self.family is not None:
            # Convert from OBP invocation return type for legacy family
            sig = inspect.signature(type(self).get_invocation(self.family))
            return xr.DataTree.geoips.wrap_from_legacy(
                result=result,
                return_type=sig.return_annotation,
                reattach_attrs=pre_call_attrs,
                plugin_name=getattr(self, "name", "result"),
                plugin_kind=getattr(self, "interface", "unknown"),
            )
        else:
            return result

    @staticmethod
    def _capture_attrs(data):
        """Return a dict copy of ``data.attrs`` when available, or None.

        Family output converters (e.g. ``numpy_to_dataset``) rebuild an
        object from scratch and lose upstream metadata.  Capturing attrs
        before ``_pre_call`` strips the original input lets
        ``_post_call`` re-apply them after conversion.

        Parameters
        ----------
        data : Any
            The unwrapped-but-not-yet-input-converted upstream payload.

        Returns
        -------
        dict or None
            Shallow copy of ``data.attrs``, or None if *data* has no
            ``attrs`` property.

        Notes
        -----
        TODO: review what if any of _unwrap needs to be included here given change in
        usage post refactor
        """
        if data is None:
            return None
        if hasattr(data, "attrs"):
            attrs = data.attrs
            if isinstance(attrs, dict):
                return dict(attrs)
        return None

    def _invoke(self, data=None, *input_args, _obp_initiated=False, **input_kwargs):
        """Call the main plugin method.

        Additionally, filter out unaccepted arguments if initiated via the OBP.
        Unwrap / wrap and family-specific type conversions are handled by
        ``_pre_call()`` and ``_post_call()``.

        Parameters
        ----------
        data : R, optional
            The input data for the plugin.
        _obp_initiated : bool, optional
            Whether or not this plugin is being called via the order based procflow.
            Defaults to False.

        Returns
        -------
        data
            The processed data.

        Notes
        -----
        TODO: review docstring post refactor
        """
        pre_call_attrs = self._capture_attrs(data)
        call_args, call_kwargs = self._pre_call(
            data, *input_args, _obp_initiated=_obp_initiated, **input_kwargs
        )
        result = self.call(*call_args, **call_kwargs)
        return self._post_call(
            result=result,
            _obp_initiated=_obp_initiated,
            pre_call_attrs=pre_call_attrs,
            pre_call_args=call_args,
            pre_call_kwargs=call_kwargs,
        )

    def __init__(self, module=None):
        """
        Initialize the plugin object inheriting from BaseClasePlugin.

        Parameters
        ----------
        module: ModuleType, default=None
            The module from which the class-based plugin originated. This is used to
            collect metadata from the module and attach it to the plugin object. The
            metadata can then be used during validation to indicate where failing
            plugins originated. If None, the 'testing' attributes will be set to a
            string value that can also be used in tests.
        """
        if module:
            self.module_name = module.__name__
            self.module_path = module.__file__
        else:
            self.module_name = "UnnamedModule"
            self.module_path = Path("UnsetPath")

    def _display_fields(self):
        """Collect the fields used by `__repr__` and `__str__`, in a stable order.

        The `package` entry is derived from `module_name`, which the plugin registry
        builds as the package name followed by the plugin's dotted module path. A
        plugin created without a module reports a package of 'UnnamedModule'.

        Every field is reported, missing attributes show as None, fields are in
        alphabetical order, and package comes last.

        Returns
        -------
        dict
            - A mapping of field name to field value.
        """
        exported_fields = sorted(("name", "interface", "module_name"))
        fields = {
            field_name: getattr(self, field_name, None)
            for field_name in exported_fields
        }
        fields["package"] = fields["module_name"].split(".")[0]
        return fields

    def __repr__(self):
        """Class BaseClassPlugin repr method.

        Returns a single-line representation of the plugin, such as
        `ReadersPlugin(interface='...', module_name='...' , name='...', package='...')`.
        In the case where you were looking at the 'abi_netcdf' reader:

        interface   = 'readers'
        module_name = 'geoips.plugins.classes.readers.abi_netcdf'
        name        = 'abi_netcdf'
        package     = 'geoips'
        """
        rendered_fields = ", ".join(
            f"{field_name}={field_value!r}"
            for field_name, field_value in self._display_fields().items()
        )
        return f"{self.__class__.__name__}({rendered_fields})"

    def __str__(self):
        """Class BaseClassPlugin str method.

        Returns a short description of the plugin, such as
        `abi_netcdf (readers plugin from geoips)`.
        """
        fields = self._display_fields()
        plugin_name = fields.get("name")
        if not plugin_name:
            # Without a name there is nothing human-readable to report, so fall back to
            # the full representation.
            return self.__repr__()

        interface_name = fields.get("interface")
        description = (
            f"{interface_name} plugin" if interface_name else "NoInterface plugin"
        )

        package_name = fields.get("package")
        if package_name:
            description = f"{description} from {package_name}"

        return f"{plugin_name} ({description})"

    def __init_subclass__(cls, *, abstract=False, **kwargs) -> None:
        """
        Initialize a subclass of the plugin.

        Parameters
        ----------
        abstract : bool, optional
            If True, the subclass is treated as abstract. When treated as abstract,
            validation is disabled in __init_subclass__. Defaults to False.

        Raises
        ------
        TypeError
            If the subclass does not define the required attributes.
        TypeError
            If the subclass does not implement the call() method.
        TypeError
            If the subclass overrides the __call__() method.

        Returns
        -------
        None
        """
        super().__init_subclass__(**kwargs)

        # Treat the root as abstract and honor explicit marker
        if cls is BaseClassPlugin or abstract:
            cls.__plugin_abstract__ = True
            return

        # Enforce required attributes and run attribute checkers if they exist
        for attr in cls.required_attributes:
            # Ensure required attributes are defined
            if not hasattr(cls, attr):
                raise TypeError(f"{cls.__name__} must define '{attr}' attribute")

            # Run attribute checker for the current attribute if it exists
            attribute_checker = getattr(cls, f"_check_{attr}_attribute", None)
            if attribute_checker is not None:
                attribute_checker(cls)

        # Prevent overriding __call__ in a True class-based plugin
        if "__call__" in cls.__dict__:
            raise TypeError(f"{cls.__name__} cannot override __call__")

        # Fetch and begin preparing the _call callable from call
        try:
            call_method = cls.__dict__.get("call")
        except AttributeError:
            raise TypeError(f"{cls.__name__} must implement call()")

        @functools.wraps(call_method)
        def _call(self, data=None, *args, **kwargs):
            return cls._invoke(self, data, *args, **kwargs)

        # Ensure proper method with self argument
        call_signature = inspect.signature(call_method)
        self_param = inspect.Parameter(
            "self",
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        )
        call_params = [
            p for p in call_signature.parameters.values() if p.name != "self"
        ]
        _call.__signature__ = call_signature.replace(
            parameters=[self_param] + call_params
        )
        _call.__annotations__ = getattr(call_method, "__annotations__", {})

        # Set __call__ to this processed _call callable
        cls.__call__ = _call
