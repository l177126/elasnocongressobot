import csv

import pandas as pd
import pytest

import sync_spreadsheets
from df_config import CANONICAL_COLUMNS

TODAY = "20261129"
OLD_HEADER = {"camara": "id,urlInteiroTeor\n1,x\n", "senado": "id,Ementa\n1,x\n"}


class FakeSheet:
    def __init__(self):
        self.cleared = 0
        self.written = None

    def clear(self):
        self.cleared += 1

    @property
    def ids(self):
        return list(self.written["id"])


@pytest.fixture(autouse=True)
def folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        sync_spreadsheets, "set_with_dataframe",
        lambda sheet, df: setattr(sheet, "written", df),
    )
    return tmp_path


@pytest.fixture
def sheets():
    return {"camara": FakeSheet(), "senado": FakeSheet()}


def write(name, *rows):
    """Write a canonical CSV. Each row is (id, ementa); no rows means header only."""
    records = [{"id": i, "ementa": text} for i, text in rows]
    pd.DataFrame(records, columns=CANONICAL_COLUMNS).to_csv(name, index=False)


def read(name):
    return pd.read_csv(name)


def header(name):
    with open(name, newline="", encoding="utf-8") as f:
        return next(csv.reader(f))


def snapshot(folder):
    return {path.name: path.read_bytes() for path in folder.iterdir()}


@pytest.mark.parametrize("old_history", [None, ""])
def test_first_run_creates_the_history(folder, sheets, old_history):
    for casa in sheets:
        write(f"{casa}_{TODAY}.csv", (1, "a"))
        if old_history is not None:
            (folder / f"{casa}.csv").write_text(old_history)

    sync_spreadsheets.sync_houses(sheets, TODAY)

    for casa, sheet in sheets.items():
        assert header(f"{casa}.csv") == CANONICAL_COLUMNS
        assert list(sheet.written.columns) == CANONICAL_COLUMNS
        assert (sheet.cleared, sheet.ids) == (1, [1])


def test_first_run_validates_the_daily_file(folder, sheets):
    pd.DataFrame([{"id": 1, "surpresa": "x"}]).to_csv(f"camara_{TODAY}.csv", index=False)
    write(f"senado_{TODAY}.csv", (1, "a"))

    sync_spreadsheets.sync_houses(sheets, TODAY)

    assert header("camara.csv") == CANONICAL_COLUMNS


def test_daily_rows_are_merged_by_id_and_win(folder, sheets):
    for casa in sheets:
        write(f"{casa}.csv", (1, "old 1"), (2, "old 2"))
        write(f"{casa}_{TODAY}.csv", (2, "new 2"), (3, "new 3"))

    sync_spreadsheets.sync_houses(sheets, TODAY)

    for casa, sheet in sheets.items():
        history = read(f"{casa}.csv")
        assert header(f"{casa}.csv") == CANONICAL_COLUMNS
        assert list(history["id"]) == [2, 3, 1]
        assert list(history["ementa"]) == ["new 2", "new 3", "old 1"]
        assert sheet.ids == [2, 3, 1]


@pytest.mark.parametrize("daily", ["zero bytes", "header only"])
def test_day_without_rows_keeps_the_history_and_rewrites_the_sheet(folder, sheets, daily):
    for casa in sheets:
        # Written by hand so that any rewrite of the file would show up
        (folder / f"{casa}.csv").write_text(
            ",".join(CANONICAL_COLUMNS) + "\n" + "1,PL,00027" + "," * 57 + "\n"
        )
        if daily == "zero bytes":
            (folder / f"{casa}_{TODAY}.csv").write_bytes(b"")
        else:
            write(f"{casa}_{TODAY}.csv")
    before = snapshot(folder)

    sync_spreadsheets.sync_houses(sheets, TODAY)

    assert snapshot(folder) == before
    for sheet in sheets.values():
        assert (sheet.cleared, sheet.ids) == (1, [1])


def test_zero_byte_daily_file_is_logged_as_a_warning(folder, sheets, caplog):
    for casa in sheets:
        write(f"{casa}.csv", (1, "a"))
        (folder / f"{casa}_{TODAY}.csv").write_bytes(b"")

    sync_spreadsheets.sync_houses(sheets, TODAY)

    assert f"camara_{TODAY}.csv" in caplog.text


@pytest.mark.parametrize("old_history", [None, "", "header only"])
@pytest.mark.parametrize("daily", ["zero bytes", "header only"])
def test_nothing_to_publish_leaves_the_sheet_alone(folder, sheets, old_history, daily):
    for casa in sheets:
        if old_history == "header only":
            write(f"{casa}.csv")
        elif old_history is not None:
            (folder / f"{casa}.csv").write_text(old_history)
        if daily == "zero bytes":
            (folder / f"{casa}_{TODAY}.csv").write_bytes(b"")
        else:
            write(f"{casa}_{TODAY}.csv")
    before = snapshot(folder)

    sync_spreadsheets.sync_houses(sheets, TODAY)

    assert snapshot(folder) == before
    for sheet in sheets.values():
        assert (sheet.cleared, sheet.written) == (0, None)


def test_house_with_nothing_to_publish_does_not_block_the_other(folder, sheets):
    (folder / f"camara_{TODAY}.csv").write_bytes(b"")
    write(f"senado_{TODAY}.csv", (1, "a"))

    sync_spreadsheets.sync_houses(sheets, TODAY)

    assert sheets["camara"].cleared == 0
    assert sheets["senado"].ids == [1]


@pytest.mark.parametrize("broken", ["history", "daily"])
@pytest.mark.parametrize("daily_rows", [True, False])
def test_old_format_in_the_second_house_stops_before_any_write(folder, sheets, broken, daily_rows):
    write("camara.csv", (1, "a"))
    write(f"camara_{TODAY}.csv", (2, "b"))
    write("senado.csv", (1, "a"))
    if daily_rows:
        write(f"senado_{TODAY}.csv", (2, "b"))
    else:
        (folder / f"senado_{TODAY}.csv").write_bytes(b"")
    name = "senado.csv" if broken == "history" else f"senado_{TODAY}.csv"
    (folder / name).write_text(OLD_HEADER["senado"])
    before = snapshot(folder)

    with pytest.raises(ValueError, match="Ementa"):
        sync_spreadsheets.sync_houses(sheets, TODAY)

    assert snapshot(folder) == before
    assert [sheet.cleared for sheet in sheets.values()] == [0, 0]


def test_missing_daily_file_stops_before_any_write(folder, sheets):
    write("camara.csv", (1, "a"))
    write(f"camara_{TODAY}.csv", (2, "b"))
    write("senado.csv", (1, "a"))
    before = snapshot(folder)

    with pytest.raises(FileNotFoundError):
        sync_spreadsheets.sync_houses(sheets, TODAY)

    assert snapshot(folder) == before
    assert [sheet.cleared for sheet in sheets.values()] == [0, 0]


def test_failing_sheet_does_not_lose_the_other_house_history(folder, sheets):
    for casa in sheets:
        write(f"{casa}.csv", (1, "a"))
        write(f"{casa}_{TODAY}.csv", (2, "b"))

    def unavailable():
        raise ConnectionError("Google Sheets unavailable")

    sheets["camara"].clear = unavailable

    with pytest.raises(ConnectionError):
        sync_spreadsheets.sync_houses(sheets, TODAY)

    for casa in sheets:
        assert list(read(f"{casa}.csv")["id"]) == [2, 1]
