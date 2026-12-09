# # # This source code is subject to the license referenced at
# # # https://github.com/NRLMMD-GEOIPS.

"""Pydantic-annotated DataTree-referenced types for plugin call signatures.

TODO: full docstring (including reference to accessor)
"""

from typing import Annotated, Any

import xarray as xr
from pydantic import Field

from geoips.utils.types.annotations import DatasetDict, NdarrayList
from geoips.utils.types.alias_path import GeoipsAliasPath

# General legacy Dataset input
MutableDatasetAlias = Annotated[
    xr.Dataset, Field(validation_alias=GeoipsAliasPath("data", "as_mutable_dataset"))
]

# As used in algorithms, interpolators, manual, readers
FlattenedDatasetAlias = Annotated[
    xr.Dataset, Field(validation_alias=GeoipsAliasPath("data", "as_flattened_dataset"))
]

# As used in colormappers
MplColorsInfoAlias = Annotated[
    dict,
    Field(validation_alias=GeoipsAliasPath("data", "dataset_attrs", "mpl_colors_info")),
]

# As used in coverage_checkers
CoverageAlias = Annotated[
    Any,  # TODO: get more specific
    Field(validation_alias=GeoipsAliasPath("data", "dataset_attrs", "coverage")),
]

# As used in feature_annotators, gridline_annotators
AnnotatorSpecAlias = Annotated[
    Any,  # TODO: get more specific
    Field(validation_alias=GeoipsAliasPath("data", "annotator_spec")),
]

# As used in filename_formatters
OutputFilenamesAlias = Annotated[
    Any,  # TODO: get more specific
    Field(
        validation_alias=GeoipsAliasPath("data", "dataset_attrs", "output_filenames")
    ),
]

# As used in title_formatters
PreformattedTitleStrAlias = Annotated[
    Any,  # TODO: get more specific
    Field(validation_alias=GeoipsAliasPath("data", "dataset_attrs", "value")),
]

# As used in products
ProductNameAlias = Annotated[
    str, Field(validation_alias=GeoipsAliasPath("data", "name"))
]

# As used in output_formatters
OutputProductsAlias = Annotated[
    Any,  # TODO: get more specific
    Field(validation_alias=GeoipsAliasPath("data", "dataset_attrs", "output_products")),
]

# As used in product_defaults
ProductDefaultInfoAlias = Annotated[
    dict, Field(validation_alias=GeoipsAliasPath("data", "dataset_attrs"))
]

# As used in sectors
AreaDefAlias = Annotated[
    Any,  # TODO: get more specific
    Field(validation_alias=GeoipsAliasPath("data", "dataset_attrs", "area_definition")),
]

# For families that recieve a list[np.ndarray]
NdarrayListAlias = Annotated[
    NdarrayList,
    Field(
        validation_alias=GeoipsAliasPath(
            "data", "as_mutable_dataset", "convert_to", "ndarray_list"
        )
    ),
]

# For families that recieve a dict[str, Dataset]
SingleVariableDatasetDictAlias = Annotated[
    DatasetDict,
    Field(
        validation_alias=GeoipsAliasPath(
            "data", "as_mutable_dataset", "convert_to", "single_var_dataset_dict"
        )
    ),
]
