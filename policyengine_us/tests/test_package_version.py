"""`policyengine_us.__version__` reports the installed distribution version.

The package reads its version from the installed distribution metadata
instead of keeping a second copy of the number in pyproject.toml, and falls
back to "0.0.0" when imported from a source tree with no metadata (issue
#893).
"""

import importlib
from importlib import metadata

import pytest

import policyengine_us

FALLBACK_VERSION = "0.0.0"


@pytest.fixture
def reload_package(monkeypatch):
    """Re-run the package's __init__, then restore it after the test."""
    yield lambda: importlib.reload(policyengine_us)
    monkeypatch.undo()
    importlib.reload(policyengine_us)


def test_version_matches_installed_distribution():
    try:
        installed = metadata.version("policyengine-us")
    except metadata.PackageNotFoundError:
        pytest.skip("policyengine-us has no installed distribution metadata")
    assert policyengine_us.__version__ == installed


def test_version_reads_distribution_metadata(tmp_path, monkeypatch, reload_package):
    dist_info = tmp_path / "policyengine_us-9.8.7.dist-info"
    dist_info.mkdir()
    (dist_info / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: policyengine-us\nVersion: 9.8.7\n"
    )
    monkeypatch.syspath_prepend(str(tmp_path))

    assert reload_package().__version__ == "9.8.7"


def test_version_falls_back_without_distribution_metadata(monkeypatch, reload_package):
    def missing(name):
        raise metadata.PackageNotFoundError(name)

    monkeypatch.setattr(metadata, "version", missing)

    assert reload_package().__version__ == FALLBACK_VERSION
