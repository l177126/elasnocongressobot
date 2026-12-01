"""Migrate legacy history files (camara.csv / senado.csv) to the canonical schema.

One-off helper for issue #23. The old spiders wrote the source column names
(e.g. urlInteiroTeor, Ementa); the new pipeline refuses those names, so this
script must be run once before the first sync after deploying the new spiders.

For each file it:

- skips missing and empty (0 byte) files, so it is safe to point at a whole day;
- skips files that are already canonical (idempotent);
- writes a ``.csv.bak`` backup before overwriting anything;
- checks afterwards that the row count and every value survived the rename.

Usage (from src/, like run_models.py / sync_spreadsheets.py):

    python3 migrate_legacy_csvs.py camara.csv senado.csv
"""
import shutil
import sys
from pathlib import Path

import pandas as pd

from df_config import RENAME_MAPS
from utils_df_validation import LEGACY_COLUMNS


def detect_casa(path):
    name = Path(path).name.lower()
    if name.startswith("camara"):
        return "camara"
    if name.startswith("senado"):
        return "senado"
    raise ValueError(f"{path}: cannot tell which house this file belongs to")


def migrate_file(path):
    path = Path(path)
    if not path.exists():
        print(f"{path}: does not exist, skipping")
        return
    if path.stat().st_size == 0:
        print(f"{path}: empty, skipping")
        return

    df = pd.read_csv(path)
    if not any(column in LEGACY_COLUMNS for column in df.columns):
        print(f"{path}: already canonical, skipping")
        return

    casa = detect_casa(path)
    rename_map = RENAME_MAPS[casa]
    original = df.copy()

    renamed = df.rename(columns=rename_map)
    if len(renamed.columns) != len(df.columns):
        raise ValueError(
            f"{path}: rename would collapse two columns into one; aborting"
        )

    backup = Path(str(path) + ".bak")
    shutil.copy2(path, backup)
    renamed.to_csv(path, index=False)

    # Integrity check: same shape and same values for every renamed column.
    assert len(renamed) == len(original), f"{path}: row count changed"
    for old, new in rename_map.items():
        if old in original.columns and new in renamed.columns:
            assert renamed[new].equals(original[old]), (
                f"{path}: values changed while renaming {old} -> {new}"
            )

    print(
        f"{path}: migrated {len(renamed)} rows, "
        f"{len(rename_map)} columns renamed; backup at {backup}"
    )


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        migrate_file(arg)
