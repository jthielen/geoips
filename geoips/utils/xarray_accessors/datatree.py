# # # This source code is subject to the license referenced at
# # # https://github.com/NRLMMD-GEOIPS.

"""GeoIPS's xarray DataTree accessor."""

import logging
import functools
import inspect
from typing import Any, Callable

import xarray as xr

from geoips import deprecation
from geoips.utils.types.datatree_ditto import DataTreeDitto
from geoips.utils.xarray_accessors._shared import GeoipsAccessor, ConverterMixin
from geoips.utils.xarray_accessors.dataset import GeoipsDatasetAccessor

DEFINING_ATTRS = {
    "workflow": ("workflow_name", "geoips_version", "api_version"),
    "script": ("execution_mode", "retention_policy"),
    "step": ("step_id", "plugin_name", "plugin_version"),
    "invocation": ("__geoips_family__", "__geoips_metadata__", "__geoips_validator__")
}


@xr.register_datatree_accessor("geoips")
class GeoipsDataTreeAccessor(GeoipsAccessor, ConverterMixin):
    """GeoIPS Accessor for DataTrees."""

    accessor_type = xr.DataTree

    def __init__(self, dt):
        """Create accessor instance."""
        super().__init__(dt)

    @property
    def is_workflow_tree(self):
        """Check if this contains the attrs defining a workflow tree."""
        return all(key in self._data.attrs for key in DEFINING_ATTRS["workflow"])

    @property
    def is_script_tree(self):
        """Check if this contains the attrs defining a script tree."""
        return all(key in self._data.attrs for key in DEFINING_ATTRS["script"])

    @property
    def is_step_tree(self):
        """Check if this contains the attrs defining a step tree."""
        return all(key in self._data.attrs for key in DEFINING_ATTRS["step"])

    @staticmethod
    def workflow_tree_method(method: Callable) -> Callable:
        """Provide decorator to ensure this method only runs on a workflow tree."""

        @functools.wraps(method)
        def wrapper(self, *args, **kwargs):
            if not self.is_workflow_tree:
                raise TypeError(
                    (
                        f"{method.__name__} is a workflow_tree_method and this is not "
                        "a GeoIPS workflow DataTree."
                    )
                )
            return method(self, *args, **kwargs)

        return wrapper

    @staticmethod
    def script_tree_method(method: Callable) -> Callable:
        """Provide decorator to ensure this method only runs on a script tree."""

        @functools.wraps(method)
        def wrapper(self, *args, **kwargs):
            if not self.is_script_tree:
                raise TypeError(
                    (
                        f"{method.__name__} is a script_tree_method and this is not a "
                        "GeoIPS script DataTree."
                    )
                )
            return method(self, *args, **kwargs)

        return wrapper

    @staticmethod
    def step_tree_method(method: Callable) -> Callable:
        """Proveide decorator to ensure this method only runs on a step tree."""

        @functools.wraps(method)
        def wrapper(self, *args, **kwargs):
            if not self.is_step_tree:
                raise TypeError(
                    (
                        f"{method.__name__} is a step_tree_method and this is not a "
                        "GeoIPS step DataTree."
                    )
                )
            return method(self, *args, **kwargs)

        return wrapper

    @classmethod
    def from_dict_with_metadata(cls, xarray_dict: dict) -> xr.DataTree:
        """Convert a flat (non nested) dictionary of arrays to DataTree, adding meta.

        Parameters
        ----------
        xarray_dict: dict
            Dictionary of xarray objects to be given to `xarray.DataTree.from_dict`,
            with the exception of the reserved key "METADATA", which is instead
            included as the root data.
        """
        tmp_meta = xarray_dict.pop("METADATA")
        return xr.DataTree(
            name="METADATA", data=tmp_meta, children=xr.DataTree.from_dict(xarray_dict)
        )

    @property
    def has_data_vars(self) -> bool:
        """Return whether this DataTree or any descendant contains data variables.

        Returns
        -------
        bool
            ``True`` if this DataTree itself carries data variables, or any of its
            descendant nodes do.
        """
        if self._data.dataset is not None and bool(self._data.dataset.data_vars):
            return True
        return any(child.geoips.has_data_vars for child in self._data.children.values())

    @property
    def as_mutable_dataset(self) -> xr.Dataset:
        """Return a mutable Dataset flattening this DataTree and its descendants.

        ``DataTree.dataset`` returns an immutable ``DatasetView``. Plugins that write
        back into the dataset (e.g. ``xobj[product_name] = ...``) need a mutable
        ``xr.Dataset``. This helper recursively collects every descendant that carries
        data variables, merges them into a single mutable Dataset, propagates node
        attributes, and applies ``geoips.normalize_standard_coords`` so the result
        matches the GeoIPS coordinate convention legacy ``call()`` methods expect.
        ``attrs`` are merged with node attrs taking precedence.

        Notes
        -----
        This may be applied to a reader-style multi-level tree (root attrs-only,
        sub-children holding each variable group) or a single-level multi-child tree.
        """
        datasets = []
        if self._data.dataset is not None and bool(self._data.dataset.data_vars):
            datasets.append(self._data.to_dataset())
        for child in self._data.children.values():
            if child.geoips.has_data_vars:
                datasets.append(child.geoips.as_mutable_dataset)

        if not datasets:
            dataset = xr.Dataset(attrs=dict(self._data.attrs))
        elif len(datasets) == 1:
            dataset = datasets[0].copy(deep=True)
        else:
            dataset = xr.merge(datasets).copy(deep=True)
        dataset.attrs = {**dict(self._data.attrs), **dict(dataset.attrs)}
        return dataset.geoips.normalize_standard_coords()

    @property
    def annotator_spec(self) -> dict | None:
        """Get annotator spec dict from dataset attrs."""
        spec = self.dataset_attrs.get("spec", None)
        return {"spec": spec} if spec is not None else None

    @property
    def dataset_attrs(self) -> dict:
        """Get dict of attrs of this tree's dataset."""
        return dict(self._data.dataset.attrs) if self._data.dataset is not None else {}

    @property
    def name(self) -> str | None:
        """Get the name of this tree as a string, or None if does not exist."""
        this_name = getattr(self._data, "name", None)
        return str(this_name) if this_name is not None else None

    @property
    def as_flattened_dataset(self) -> xr.Dataset:
        """Extract the flattened Dataset payload from this DataTree for legacy plugins.

        Reader plugins produce DataTrees with child nodes per dataset key
        (``/METADATA``, ``/wind_speed``, …). The root Dataset has no data variables,
        only attrs. Legacy plugins expect a single flat Dataset, so children are merged
        here into one.

        In contrast to ``dt.geoips.as_mutable_dataset``, this does not perform a deep
        copy of DataTree contents nor does it recursively descend into the tree beyond
        first-level children.
        """
        if (
            self._data.dataset is not None
            and not self._data.dataset.data_vars
            and self._data.children
        ):
            children = list(self._data.children.values())
            if len(children) == 1:
                ds = children[0].to_dataset()
            else:
                ds = xr.merge([c.to_dataset() for c in children])
            for k, v in self._data.dataset.attrs.items():
                ds.attrs.setdefault(k, v)
        else:
            ds = self._data.dataset
        return ds.geoips.normalize_standard_coords()

    @step_tree_method
    def prepare_inputs(self, invocation_stub, *args, **kwargs):
        r"""Prepare generic OBP-supplied args and kwargs for an invocation pattern.
        
        Parameters
        ----------
        invocation_stub: Callable
            Callable decorated by GeoIPS's ``@invocation`` with Pydantic ``Field``
            annotated parameters for aliasing; typically an overload stub
            function.
        \*args:
            Positional arguments to supply to the invocation.
        \*\*kwargs:
            Keyword arguments to supply to the invocation.

        Returns
        -------
        args, kwargs
            Tuple of args and kwargs to be supplied to a function/method following
            this invocation's signature.
        """
        # Validate input invocation-overload
        for attr in DEFINING_ATTRS["invocation"]:
            if not hasattr(invocation_stub, attr):
                raise ValueError((
                    f"Function {invocation_stub.__qualname__} missing required "
                    f"attribute '{attr}'. Ensure it is an overload decorated with"
                    "@invocation."
                ))
        # Issue deprecation warning if present
        if getattr(invocation_stub, "__deprecated__", None) is not None:
            if invocation_stub.__geoips_metadata__.get("deprecation_as_pending"):
                deprecation.pending_deprecation_warning(
                    invocation_stub.__deprecated__, stacklevel=3
                )
            else:
                deprecation.deprecation_warning(
                    invocation_stub.__deprecated__, stacklevel=3
                )
        # If we need to rename any kwargs (such as this signature expecting something
        # called `data` which is not the standard StepDataTree), do so
        data_key = "data"
        if "args_mapping" in invocation_stub.__geoips_metadata__:
            for k, v in invocation_stub.__geoips_metadata__["args_mapping"].items():
                if k in kwargs:
                    kwargs[v] = kwargs.pop(k)
                elif k == "data":
                    # Special handling of injected StepDataTree argument
                    data_key = v
        # Inject this StepDataTree
        kwargs[data_key] = self._data
        # Bind partial, to resolve any alias-supplying args input positionally
        sig = inspect.signature(invocation_stub)
        pre_bound_args = sig.bind_partial(*args, **kwargs)
        # Supply args to validator to map aliases
        nonvalidator_positional_args = pre_bound_args.arguments.get("args", ())
        validator_args = {}
        for k, v in pre_bound_args.arguments.items():
            if k == "kwargs":
                for kwarg_k, kwarg_v in v:
                    validator_args[kwarg_k] = kwarg_v
            elif k == "args":
                continue
            validator_args[k] = v
        inputs_model = invocation_stub.__geoips_validator__.model_construct(
            **validator_args
        )
        # Remap to function TODO ensure this doesn't have weird quirks with
        # positional-only args
        bound_args = sig.bind_partial(
            *nonvalidator_positional_args,
            **dict(inputs_model)
        )
        return bound_args.args, bound_args.kwargs

    def unwrap_for_legacy(self, logger: logging.Logger | None = None):
        """Unwrap this DataTree or DataTreeDitto to the 'original' type.

        If the input is a ``DataTreeDitto``, call ``get_original()`` to recover the
        native object (numpy array, Dataset, dict, …) that was originally passed to the
        constructor. If the input is a plain ``xr.DataTree`` that contains a
        ``DataTreeDitto`` dataset, extract and unwrap it.

        For multi-input DataTrees (collected by ``Workflow._collect_upstream_data``) the
        root dataset carries no ``_ditto_original_type``. In that case:

        * A single child is unwrapped directly.
        * Multiple children pass through unchanged (the aliases in the caller's
          invocation-overload handles extraction).

        Returns
        -------
        Any
            The unwrapped native object.
        """
        if isinstance(self._data, DataTreeDitto):
            return self._data.get_original()
        children = dict(self._data.children)
        if children and not self._data.ds.attrs.get("_ditto_original_type"):
            if len(children) == 1:
                child = next(iter(children.values()))
                if isinstance(child, DataTreeDitto):
                    return child.get_original()
                return child
            return self._data
        try:
            return DataTreeDitto(self._data.ds).get_original()
        except (TypeError, ValueError, RuntimeError) as exc:
            if logger is not None:
                logger.debug("Could not unwrap DataTree to original: %s", exc)
            return self._data

    @staticmethod
    def _attach_attrs(data_with_attrs: Any, attrs: dict | None = None):
        """TODO attach attrs."""
        if attrs and hasattr(data_with_attrs, "attrs"):
            for k, v in attrs.items():
                data_with_attrs.attrs.setdefault(k, v)
        return data_with_attrs

    @classmethod
    def wrap_from_legacy(
        cls,
        result: Any,
        return_type: type,
        reattach_attrs: dict | None = None,
        plugin_name: str = "result",
        plugin_kind: str = "unknown",
    ):
        """TODO add docstring."""
        # Check for pass-through or near-pass-through conditions
        if result is None:
            return result
        elif isinstance(result, DataTreeDitto):
            return GeoipsDataTreeAccessor._attach_attrs(result, reattach_attrs)
        elif isinstance(result, xr.DataTree):
            datatree = GeoipsDataTreeAccessor._attach_attrs(result, reattach_attrs)
            return DataTreeDitto.from_datatree(datatree)
        # Now try for DataTreeDitto conversion, with dataset pathway preference
        try:       
            dataset_converter = GeoipsDatasetAccessor.convert_from.get(
                return_type, None
            )
            if dataset_converter is not None:
                # Prefer direct result -> Dataset -> DataTreeDitto, if exists
                ds = dataset_converter(result)
                ds = GeoipsDataTreeAccessor._attach_attrs(ds, reattach_attrs)
                ds = ds.geoips.normalize_standard_coords()
            elif isinstance(result, xr.Dataset):
                ds = GeoipsDataTreeAccessor._attach_attrs(result, reattach_attrs)
                ds = ds.geoips.normalize_standard_coords()
            elif isinstance(result, (str, int, float, bool)):
                ds = xr.Dataset(attrs={"value": result})
            else:
                # No known dataset conversion, attempt to wrap directly (may fail!)
                return DataTreeDitto(result, name=plugin_name)
            # If reached, we have a proper dataset
            return DataTreeDitto(ds, name=plugin_name)  
        except TypeError as exc:
            raise TypeError(
                f"Plugin '{plugin_name}' (kind '{plugin_kind}') returned a value of "
                f"type '{type(result).__module__}.{type(result).__name__}' that "
                f"could not be wrapped in a DataTreeDitto because no converter is "
                f"registered for it. Either return a supported type (DataTree, "
                f"Dataset, DataArray, ndarray, dict, list, or a scalar) or "
                f"register a converter for this type. See "
                f"geoips.utils.types.converters for examples.\n"
                f"Original error: {exc}"
            ) from exc
