# # # This source code is subject to the license referenced at
# # # https://github.com/NRLMMD-GEOIPS.

"""Pre-defined annotation shortcuts, for consistency in type-based registries."""

from typing import Annotated

from pydantic import AfterValidator

import numpy as np
import xarray as xr

# Simple shortcuts
NdarrayList = list[np.ndarray]
DatasetDict = dict[str, xr.Dataset]

# Annotated types with validations
WorkflowDataTree = Annotated[
    xr.DataTree, AfterValidator(lambda dt: dt.geoips.validate.is_workflow_tree)
]
StepDataTree = Annotated[
    xr.DataTree, AfterValidator(lambda dt: dt.geoips.validate.is_step_tree)
]
