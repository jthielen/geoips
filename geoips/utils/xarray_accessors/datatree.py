# # # This source code is subject to the license referenced at
# # # https://github.com/NRLMMD-GEOIPS.

"""GeoIPS's xarray DataTree accessor."""

import functools
from typing import Annotated, Callable

from pydantic import AfterValidator
import xarray as xr

from geoips.utils.xarray_accessors._shared import GeoipsAccessor, ConverterMixin

DEFINING_ATTRS = {
    "workflow": ("workflow_name", "geoips_version", "api_version"),
    "script": ("execution_mode", "retention_policy"),
    "step": ("step_id", "plugin_name", "plugin_version"),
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


# Define annotations for validated typing (skip script tree until found to be needed)
WorkflowDataTree = Annotated[
    xr.DataTree, AfterValidator(lambda dt: dt.geoips.validate.is_workflow_tree)
]
StepDataTree = Annotated[
    xr.DataTree, AfterValidator(lambda dt: dt.geoips.validate.is_step_tree)
]
