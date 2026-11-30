import logging

import pandas as pd

from df_config import CANONICAL_COLUMNS, RENAME_MAP_CAMARA, RENAME_MAP_SENADO

logger = logging.getLogger(__name__)

# Source names that must have been renamed before reaching this point.
LEGACY_COLUMNS = {
    old
    for rename_map in (RENAME_MAP_CAMARA, RENAME_MAP_SENADO)
    for old, new in rename_map.items()
    if old != new
}


def validate_columns(df: pd.DataFrame, dataset: str) -> pd.DataFrame:
    """
    Return the DataFrame with exactly the canonical columns, in order.

    Missing columns are added empty and unknown ones are dropped, both with a
    warning. Raises ValueError if any old column name is present, because
    dropping those would silently lose data.
    """
    legacy = [column for column in df.columns if column in LEGACY_COLUMNS]
    if legacy:
        raise ValueError(
            f"{dataset}: data still uses old column names: {', '.join(legacy)}. "
            "Rename them to the canonical schema before continuing."
        )

    missing = [column for column in CANONICAL_COLUMNS if column not in df.columns]
    if missing:
        logger.warning(f"{dataset}: missing columns added empty: {', '.join(missing)}")

    unknown = [column for column in df.columns if column not in CANONICAL_COLUMNS]
    if unknown:
        logger.warning(f"{dataset}: unknown columns dropped: {', '.join(map(str, unknown))}")

    return df.reindex(columns=CANONICAL_COLUMNS)
