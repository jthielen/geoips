# # # This source code is subject to the license referenced at
# # # https://github.com/NRLMMD-GEOIPS.

"""GeoIPS's xarray DataTree accessor."""

import functools
from typing import Annotated, Callable

from pydantic import AfterValidator
import xarray as xr

from geoips.utils.xarray_accessors._shared import GeoipsAccessor

DEFINING_ATTRS = {
    "workflow": ("workflow_name", "geoips_version", "api_version"),
    "script": ("execution_mode", "retention_policy"),
    "step": ("step_id", "plugin_name", "plugin_version"),
}


@xr.register_datatree_accessor("geoips")
class GeoipsDataTreeAccessor(GeoipsAccessor):
    def __init__(self, dt):
        super().__init__(dt)

    @property
    def is_workflow_tree(self):
        return all(key in self._data.attrs for key in DEFINING_ATTRS["workflow"])

    @property
    def is_script_tree(self):
        return all(key in self._data.attrs for key in DEFINING_ATTRS["script"])

    @property
    def is_step_tree(self):
        return all(key in self._data.attrs for key in DEFINING_ATTRS["step"])

    @staticmethod
    def workflow_tree_method(method: Callable) -> Callable:
        @functools.wraps(method)
        def wrapper(self, *args, **kwargs):
            if not self.is_workflow_tree:
                raise TypeError(
                    f"{method.__name__} is a workflow_tree_method and this is not a GeoIPS workflow DataTree."
                )
            return method(self, *args, **kwargs)

        return wrapper

    @staticmethod
    def script_tree_method(method: Callable) -> Callable:
        @functools.wraps(method)
        def wrapper(self, *args, **kwargs):
            if not self.is_script_tree:
                raise TypeError(
                    f"{method.__name__} is a script_tree_method and this is not a GeoIPS script DataTree."
                )
            return method(self, *args, **kwargs)

        return wrapper

    @staticmethod
    def step_tree_method(method: Callable) -> Callable:
        @functools.wraps(method)
        def wrapper(self, *args, **kwargs):
            if not self.is_step_tree:
                raise TypeError(
                    f"{method.__name__} is a step_tree_method and this is not a GeoIPS step DataTree."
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


# Define annotations for validated typing (skipping script tree until found as needed)
WorkflowDataTree = Annotated[
    xr.DataTree, AfterValidator(lambda dt: dt.geoips.validate.is_workflow_tree)
]
StepDataTree = Annotated[
    xr.DataTree, AfterValidator(lambda dt: dt.geoips.validate.is_step_tree)
]
