import base64
import io
import json

import pytest
from PIL import Image

from macroforge.core.actions import new_action as A
from macroforge.core.macro import Macro
from macroforge.storage.macro_manager import MacroImportError, MacroManager, MacroNotFound


@pytest.fixture
def mm(tmp_path):
    return MacroManager(tmp_path / "lib")


def png(size=(20, 20), color="red") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return buf.getvalue()


def test_save_load_list_rename_duplicate_delete(mm):
    m = Macro(name="Alpha")
    m.actions = [A("click", x=1, y=2), A("type_text", text="é")]
    mm.save(m)
    again = mm.load(m.id)
    assert again.to_dict()["actions"] == m.to_dict()["actions"]
    assert [i.name for i in mm.list_macros()] == ["Alpha"]
    mm.rename(m.id, "Beta")
    dup = mm.duplicate(m.id)
    assert dup.id != m.id and dup.name == "Beta (copy)"
    assert [i.name for i in mm.list_macros()] == ["Beta", "Beta (copy)"]
    mm.delete(m.id)
    assert [i.name for i in mm.list_macros()] == ["Beta (copy)"]
    assert list(mm.trash_dir.iterdir())                     # recoverable, not erased
    with pytest.raises(MacroNotFound):
        mm.load(m.id)


def test_saving_twice_keeps_a_backup(mm):
    m = mm.create("x")
    m.name = "y"
    mm.save(m)
    assert (mm.macros_dir / m.id / "macro.json.bak").exists()


def test_ids_cannot_escape_the_library(mm):
    for bad in ("../etc", "..", "a/b", "", "ABCDEF123456", "x" * 40, None):
        with pytest.raises(MacroNotFound):
            mm.load(bad)
        assert not mm.exists(bad)
    with pytest.raises(ValueError):
        mm.asset_path("abcdef123456", "../../x.png")


def test_a_damaged_file_does_not_hide_the_other_macros(mm):
    good = mm.create("good")
    bad = mm.create("bad")
    (mm.macros_dir / bad.id / "macro.json").write_text("{not json")
    assert [i.name for i in mm.list_macros()] == ["good"]
    with pytest.raises(ValueError):
        mm.load(bad.id)


def test_export_import_round_trip_with_images(mm, tmp_path):
    m = Macro(name="Img")
    m.actions = [A("click_image", image="btn.png"), A("wait", duration_ms=5)]
    mm.save(m)
    mm.add_asset(m.id, Image.new("RGB", (10, 10), "blue"), "btn.png")
    dest = mm.export_macro(m.id, tmp_path / "out.json")
    imported = mm.import_macro(dest)
    assert imported.id != m.id and imported.name == "Img (2)"
    assert mm.asset_exists(imported.id, "btn.png")
    assert [a.type for a in imported.actions] == ["click_image", "wait"]
    # importing the same file again never overwrites anything
    assert mm.import_macro(dest).id not in (m.id, imported.id)


def test_prune_assets_removes_unreferenced_images(mm):
    m = Macro(name="p")
    m.actions = [A("wait_image", image="keep.png")]
    mm.save(m)
    mm.add_asset(m.id, Image.new("RGB", (5, 5)), "keep.png")
    mm.add_asset(m.id, Image.new("RGB", (5, 5)), "drop.png")
    assert mm.prune_assets(m) == 1
    assert mm.asset_exists(m.id, "keep.png") and not mm.asset_exists(m.id, "drop.png")


@pytest.mark.parametrize("payload,fragment", [
    ("not json at all", "not valid JSON"),
    (json.dumps({"hello": 1}), "does not look like"),
    (json.dumps([1, 2]), "does not look like"),
    (json.dumps({"format": "macroforge-export", "macro": {"actions": "x"}}), "actions"),
    (json.dumps({"format": "macroforge-export", "macro": {"actions": []},
                 "assets": {"../../evil.png": base64.b64encode(png()).decode()}}), "Invalid image name"),
    (json.dumps({"format": "macroforge-export", "macro": {"actions": []},
                 "assets": {"a.png": "@@@not base64@@@"}}), "base64"),
    (json.dumps({"format": "macroforge-export", "macro": {"actions": []},
                 "assets": {"a.png": base64.b64encode(b"<script>alert(1)</script>").decode()}}), "damaged"),
    (json.dumps({"format": "macroforge-export", "macro": {"actions": []},
                 "assets": {"a.png": base64.b64encode(png((5000, 10))).decode()}}), "larger than"),
])
def test_hostile_imports_are_rejected_without_side_effects(mm, tmp_path, payload, fragment):
    f = tmp_path / "bad.json"
    f.write_text(payload)
    with pytest.raises(MacroImportError) as e:
        mm.import_macro(f)
    assert fragment.lower() in str(e.value).lower()
    assert mm.list_macros() == []


def test_oversized_and_too_many_assets_rejected(mm, tmp_path):
    f = tmp_path / "many.json"
    f.write_text(json.dumps({"format": "macroforge-export", "macro": {"actions": []},
                             "assets": {f"i{n}.png": "" for n in range(60)}}))
    with pytest.raises(MacroImportError):
        mm.import_macro(f)
    big = tmp_path / "big.json"
    big.write_bytes(b" " * (26 * 1024 * 1024))
    with pytest.raises(MacroImportError):
        mm.import_macro(big)


def test_imported_macros_are_never_pre_trusted(mm, tmp_path):
    m = Macro(name="risky")
    m.actions = [A("launch_app", command="calc.exe")]
    mm.save(m)
    mm.trust(m)
    assert mm.is_trusted(m)
    imported = mm.import_macro(mm.export_macro(m.id, tmp_path / "x.json"))
    assert mm.is_trusted(imported)                  # same behaviour -> same hash -> already approved by this user
    imported.actions[0].params["command"] = "evil.exe"
    assert not mm.is_trusted(imported)              # any change to what it does needs approval again
