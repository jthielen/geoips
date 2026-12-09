# # # This source code is subject to the license referenced at
# # # https://github.com/NRLMMD-GEOIPS.

"""Algorithms interface class."""

from typing import overload
from typing_extensions import deprecated

import numpy as np
import xarray as xr

from geoips import deprecation
from geoips.utils.signatures import invocation
from geoips.utils.types.aliases import (
    MutableDatasetAlias,
    NdarrayListAlias,
    VariableListAlias,
)
from geoips.utils.types.annotations import StepDataTree
from geoips.interfaces.base import BaseClassInterface
from geoips.interfaces.class_based_plugin import BaseClassPlugin

class BaseAlgorithmPlugin(BaseClassPlugin, abstract=True):
    """Base class for GeoIPS algorithm plugins.

    Plugins with ``data_tree=False`` have their inputs / outputs automatically converted
    according to the family-specific rules defined on the invocation-overloads of the
    ``call()`` method.
    """

    data_tree = False

    def _post_call(
        self,
        result=None,
        pre_call_attrs=None,
        pre_call_args=None,
        pre_call_kwargs=None,
        _obp_initiated=False,
    ):
        r"""Normalize algorithm output into ``DataTreeDitto`` and attach product_name.

        When invoked by the Order-Based Procflow (OBP), algorithm outputs are
        wrapped into a ``DataTreeDitto`` by the base ``_post_call`` so they can
        be stored as nodes in the workflow ``DataTree`` and retain step-level
        provenance.

        This override injects ``product_name`` into ``data.attrs`` before the
        base hook runs, ensuring downstream steps can access the resolved product
        name.

        Parameters
        ----------
        data : xr.Dataset | Any, optional
            Output produced by the algorithm. If it exposes ``.attrs``, metadata
            can be attached before wrapping.
        \*args : tuple
            Additional positional arguments forwarded to the base ``_post_call``.
        _obp_initiated : bool, default=False
            Indicates whether the call originated from the OBP workflow. When
            ``True``, output metadata is enriched and the result is wrapped for
            ``DataTree`` storage.
        \*\*kwargs : dict
            Additional keyword arguments forwarded to the base ``_post_call``.
            ``product_name`` is used here when available.

        Returns
        -------
        DataTreeDitto
            The normalized ``DataTreeDitto`` output for insertion into the workflow
            ``DataTree``.
        """
        if _obp_initiated and pre_call_kwargs.get("product_name") and hasattr(result, "attrs"):
            result.attrs["product_name"] = pre_call_kwargs["product_name"]
        return super()._post_call(
            result=result,
            pre_call_attrs=pre_call_attrs,
            pre_call_args=pre_call_args,
            pre_call_kwargs=pre_call_kwargs,
            _obp_initiated=_obp_initiated,
        )

    @overload
    @invocation("xarray_to_numpy")
    @deprecated(
        """
        Entity: Legacy family xarray_to_numpy
        Reference Issue: https://thielen.science/placeholder#TODO-LEGACY-FAMILIES
        Replacement: Use DataTree-native plugin instead
        Deprecated In: 2.0.0
        Removal In: Conditional (see issue)
        """,
        category=deprecation.GeoipsDeprecationWarning
    )
    def call(self, xobj: MutableDatasetAlias, **kwargs) -> np.ndarray: ...
    @overload
    @invocation("xarray_to_xarray")
    @deprecated(
        """
        Entity: Legacy family xarray_to_xarray
        Reference Issue: https://thielen.science/placeholder#TODO-LEGACY-FAMILIES
        Replacement: Use DataTree-native plugin instead
        Deprecated In: 2.0.0
        Removal In: Conditional (see issue)
        """,
        category=deprecation.GeoipsDeprecationWarning
    )
    def call(
        self,
        xobj: MutableDatasetAlias,
        variables: list[str],
        product_name: str | None = None,
        **kwargs
    ) -> xr.Dataset: ...
    @overload
    @invocation("list_numpy_to_numpy")
    @deprecated(
        """
        Entity: Legacy family list_numpy_to_numpy
        Reference Issue: https://thielen.science/placeholder#TODO-LEGACY-FAMILIES
        Replacement: Use DataTree-native plugin instead
        Deprecated In: 2.0.0
        Removal In: Conditional (see issue)
        """,
        category=deprecation.GeoipsDeprecationWarning
    )
    def call(self, arrays: NdarrayListAlias, **kwargs) -> np.ndarray: ...
    # TODO likewise for channel_combination, rgb, xarray_dict_to_xarray,
    # xarray_dict_dict_to_xarray, xarray_dict_to_xarray_dict,
    # xarray_dict_area_def_to_numpy, and scalar_to_scalar (from family conversions)
    # as well as single channel (see interface below)
    @overload
    @invocation("FAMILY")
    @deprecated(
        """
        Entity: Legacy family FAMILY
        Reference Issue: https://thielen.science/placeholder#TODO-LEGACY-FAMILIES
        Replacement: Use DataTree-native plugin instead
        Deprecated In: 2.0.0
        Removal In: Conditional (see issue)
        """,
        category=deprecation.GeoipsDeprecationWarning
    )
    def call(self, xobj: MutableDatasetAlias) -> np.ndarray: ...
    @overload
    @invocation()
    def call(self, data: StepDataTree, **kwargs) -> StepDataTree: ...


class AlgorithmsInterface(BaseClassInterface):
    """Data manipulations to apply to the dataset."""

    name = "algorithms"
    plugin_class = BaseAlgorithmPlugin

    required_args = {
        "scalar_to_scalar": [],
        "single_channel": ["arrays"],
        "channel_combination": ["arrays"],
        "list_numpy_to_numpy": ["arrays"],
        "xarray_to_numpy": ["xobj"],
        "xarray_to_xarray": ["xobj", "variables"],  # product_name optional
        "rgb": ["arrays"],
        "xarray_dict_to_xarray": ["xarray_dict"],
        "xarray_dict_dict_to_xarray": ["xarray_dict_dict"],
        "xarray_dict_to_xarray_dict": ["xarray_dict"],
        "xarray_dict_area_def_to_numpy": ["xarray_dict", "area_def"],
    }

    required_kwargs = {
        "scalar_to_scalar": ["value"],
        "single_channel": [],
        "channel_combination": [],
        "xarray_to_numpy": [],
        "xarray_to_xarray": [],
        "list_numpy_to_numpy": [],
        "rgb": [],
        "xarray_dict_to_xarray": [],
        "xarray_dict_dict_to_xarray": [],
        "xarray_dict_to_xarray_dict": [],
        "xarray_dict_area_def_to_numpy": [],
    }


algorithms = AlgorithmsInterface()
