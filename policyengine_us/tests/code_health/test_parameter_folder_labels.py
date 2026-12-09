"""Every jurisdiction and agency folder in the parameter tree needs a label.

policyengine-core labels a parameter folder from the first line of its
README (the header, minus the leading "# ") or from ``metadata.label`` in its
``index.yaml``. Without either, the parameter tree shows the raw folder name,
so Florida appeared as "fl" and New York City as "nyc" (#11719).

The check covers the folders that name an agency or a jurisdiction: every
folder directly under ``parameters/gov/``, every state under ``gov/states/``,
every territory under ``gov/territories/``, and every state and locality
under ``gov/local/``. Deeper program folders are out of scope. A folder counts
only if a parameter file sits somewhere beneath it. The scan reads files and
never builds the parameter tree.
"""

from pathlib import Path

import yaml

GOV = Path(__file__).resolve().parents[2] / "parameters" / "gov"
YAML_SUFFIXES = {".yaml", ".yml"}


def labelled_folders(gov: Path = GOV) -> list:
    """Folders that name an agency or jurisdiction, sorted by path."""
    folders = [path for path in gov.iterdir() if path.is_dir()]
    for parent in ("states", "territories", "local"):
        if (gov / parent).is_dir():
            folders += [p for p in (gov / parent).iterdir() if p.is_dir()]
    if (gov / "local").is_dir():
        for state in (gov / "local").iterdir():
            if state.is_dir():
                folders += [p for p in state.iterdir() if p.is_dir()]
    return sorted(set(folders))


def holds_parameters(folder: Path) -> bool:
    return any(
        path.suffix in YAML_SUFFIXES and path.stem != "index"
        for path in folder.rglob("*")
        if path.is_file()
    )


def folder_label(folder: Path):
    """The label core would read for the folder, or None."""
    for path in sorted(folder.iterdir()):
        if path.is_file() and path.stem.upper() == "README":
            lines = path.read_text().splitlines()
            if lines and lines[0].startswith("#"):
                label = lines[0].replace("# ", "").strip()
                if label:
                    return label
    index = folder / "index.yaml"
    if index.is_file():
        data = yaml.safe_load(index.read_text()) or {}
        label = (data.get("metadata") or {}).get("label")
        if label:
            return str(label)
    return None


def unlabelled_folders(gov: Path = GOV) -> list:
    return [
        str(folder.relative_to(gov))
        for folder in labelled_folders(gov)
        if holds_parameters(folder) and folder_label(folder) is None
    ]


def test_agency_and_jurisdiction_folders_have_labels():
    missing = unlabelled_folders()
    assert not missing, (
        "These parameter folders have no label, so the parameter tree shows "
        "the raw folder name. Add a README.md whose first line is "
        f"'# <Proper name>' (or metadata.label in index.yaml): {missing}"
    )


def test_scan_finds_readme_and_index_labels(tmp_path):
    gov = tmp_path / "gov"
    for folder in ("irs", "states/fl", "local/ny/nyc", "local/md/county", "empty"):
        (gov / folder).mkdir(parents=True)
    for folder in ("irs", "states/fl", "local/ny/nyc", "local/md/county"):
        (gov / folder / "rate.yaml").write_text("values:\n  2020-01-01: 1\n")
    (gov / "irs" / "README.md").write_text("# Internal Revenue Service (IRS)\n")
    (gov / "local" / "ny" / "READme.md").write_text("# New York\n")
    (gov / "local" / "ny" / "nyc" / "index.yaml").write_text(
        "metadata:\n  label: New York City\n"
    )
    (gov / "local" / "md" / "README.md").write_text("\n# Maryland\n")
    assert folder_label(gov / "irs") == "Internal Revenue Service (IRS)"
    assert folder_label(gov / "local" / "ny") == "New York"
    assert folder_label(gov / "local" / "ny" / "nyc") == "New York City"
    # A README whose first line is not a header gives no label.
    assert folder_label(gov / "local" / "md") is None
    assert unlabelled_folders(gov) == [
        "local",
        "local/md",
        "local/md/county",
        "states",
        "states/fl",
    ]
