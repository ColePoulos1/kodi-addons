"""Assemble a private working copy from the pinned, pristine Git tree."""
import io
import shutil
import subprocess
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "upstream/FenLightPlus"
PIN = "89415039efee51fb0718278fac8a9aba3e5f0897"
ID = "plugin.video.fenselect"
DEST = ROOT / "build" / ID


def assemble():
    archive = subprocess.check_output(
        ["git", "archive", PIN + ":plugin.video.fenlight", "--format=zip"], cwd=BASE)
    if DEST.exists():
        shutil.rmtree(DEST)
    with zipfile.ZipFile(io.BytesIO(archive)) as files:
        files.extractall(DEST)
    for path in DEST.rglob("*"):
        if path.suffix in (".py", ".xml"):
            path.write_text(path.read_text(encoding="utf8"), encoding="utf8")
    for patch in sorted((ROOT / "tools").glob("*.patch")):
        subprocess.run(["git", "apply", "--no-index", "--unidiff-zero", str(patch)],
                       cwd=DEST, check=True)
    lib = DEST / "resources/lib"
    (lib / "modules/updater.py").write_text("def update_check(*args):\n    pass\n")
    nav = lib / "indexers/navigator.py"
    nav.write_text("".join(line for line in nav.read_text().splitlines(True)
                           if "'updater." not in line))
    for path in DEST.rglob("*"):
        if path.suffix not in (".py", ".xml"):
            continue
        data = path.read_text().replace("plugin.video.fenlight", ID)
        data = data.replace("fenlight.", "fenselect.").replace("'fenlight'", "'fenselect'")
        data = data.replace("fenselect.png", "fenlight.png")
        data = data.replace("fs_filterless_search", "fenselect.filterless_search")
        data = data.replace("Fen Light+", "FenSelect").replace("Fen Light", "FenSelect")
        path.write_text(data)
    (lib / "fenlight.py").rename(lib / "fenselect.py")
    manifest = ET.parse(DEST / "addon.xml")
    addon = manifest.getroot()
    addon.set("version", "0.1.0")
    addon.set("provider-name", "ColePoulos1")
    addon.find(".//description").text = (
        "Automatic source selection for media you own. Based on Fen Light+ by "
        "thejason40 and Fen Light by Tikipeter. Requires your own configured services.")
    manifest.write(DEST / "addon.xml", encoding="utf-8")
    shutil.copytree(ROOT / "addons" / ID, DEST, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*_keys.py"))
    for path in DEST.rglob("*.py"):
        compile(path.read_bytes(), str(path), "exec")
    for node in addon.findall("extension[@library]"):
        assert (DEST / node.get("library")).exists()
    output = ROOT / "dist" / (ID + "-" + addon.get("version") + ".zip")
    output.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as package:
        for path in sorted(DEST.rglob("*")):
            if path.is_file():
                package.write(path, path.relative_to(DEST.parent))
    print(output)


if __name__ == "__main__":
    assemble()
