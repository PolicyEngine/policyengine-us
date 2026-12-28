"""Check engine-time randomness in the country package without importing it."""

from functools import cache
from pathlib import Path
from typing import NamedTuple

import pytest

from _engine_draw_scan import (
    Modules,
    _matches,
    analyse,
    check_allowlists,
    count_findings,
    draw_helpers,
    helper_calls,
)

PACKAGE = Path(__file__).resolve().parents[2]
TESTS = PACKAGE / "tests"

RATCHET = {
    # Transitional splitmix64 start month for datasets that do not yet store
    # unemployment_compensation_start_month, and the two calls that reach it.
    # They go when the national and ACS local-area releases store the column.
    (
        "variables/gov/usda/snap/eligibility/work_requirements/"
        "is_receiving_unemployment_compensation.py"
    ): {
        ("<module>", "hash constant"): 2,
        ("legacy_start_month_index", "xorshift"): 3,
        ("stored_start_month_index", "draw helper call"): 1,
        ("is_receiving_unemployment_compensation.formula", "draw helper call"): 1,
    },
}
# The number of RATCHET occurrences. Lower it when one goes; never raise it.
RATCHET_CEILING = 7

EXEMPT = {
    # SHA-256 content check of the default dataset file.
    "system.py": {
        ("<module>", "hash library"): 1,
        ("_file_sha256", "hash use"): 1,
    },
    # SHA-256 fingerprint of the build, for provenance.
    "build_metadata.py": {
        ("<module>", "hash library"): 1,
        ("get_data_build_fingerprint", "hash use"): 1,
    },
    # SHA-256 content check of a stored dataset, in a scoring preflight run
    # before a Social Security reform is scored.
    "tools/social_security_preflight.py": {
        ("<module>", "hash library"): 1,
        ("_file_sha256", "hash use"): 1,
    },
    # SHA-256 verification of inputs and outputs in the offline federal
    # tax history reference generator; the model never imports it
    # (test_model_never_imports_offline_modules).
    "tools/taxsim/generate_federal_tax_history_reference.py": {
        ("<module>", "hash library"): 1,
        ("sha256", "hash use"): 1,
    },
    # SHA-256 check of each source file in the offline ACA county benchmark
    # builder; the model never imports it (test_model_never_imports_offline_modules).
    "tools/aca/build_county_slcsp.py": {
        ("<module>", "hash library"): 1,
        ("build.read", "hash use"): 1,
    },
}
OFFLINE_MODULES = {"policyengine_us.tools.taxsim", "policyengine_us.tools.aca"}


def package_modules():
    """(relative path, module name, package name, path) of every module."""
    for path in sorted(PACKAGE.rglob("*.py")):
        if TESTS in path.parents:
            continue
        relative = path.relative_to(PACKAGE).as_posix()
        dotted = f"{PACKAGE.name}.{relative.removesuffix('.py').replace('/', '.')}"
        if dotted.endswith(".__init__"):
            module = dotted.removesuffix(".__init__")
            yield relative, module, module, path
        else:
            yield relative, dotted, dotted.rsplit(".", 1)[0], path


def _reader(path):
    return lambda: path.read_text(encoding="utf-8")


class PackageScan(NamedTuple):
    counts: dict
    helpers: set
    imports: dict
    modules: Modules


@cache
def package_scan() -> PackageScan:
    """Every module analysed once per test session."""
    listed = list(package_modules())
    modules = Modules(
        {module: (package, _reader(path)) for _, module, package, path in listed}
    )
    analyses = {
        relative: analyse(
            path.read_text(encoding="utf-8"), relative, module, package, modules
        )
        for relative, module, package, path in listed
    }
    helpers = draw_helpers(analyses, EXEMPT)
    counts = count_findings(
        {
            relative: analysis.findings + helper_calls(analysis, helpers)
            for relative, analysis in analyses.items()
        }
    )
    imports = {relative: analysis.imports for relative, analysis in analyses.items()}
    return PackageScan(counts, helpers, imports, modules)


def test_model_api_passes_on_cores_numpy_and_its_own_helpers():
    modules = package_scan().modules
    user = "policyengine_us.variables.household.person.age"
    assert "numpy" in modules.star_binds("policyengine_us.model_api", "np", user)
    assert modules.star_binds_surely("policyengine_us.model_api", "np", user)
    for api in ("policyengine_us.model_api", "policyengine_core.model_api"):
        assert "numpy.random.uniform" in modules.expand(f"{api}.np.random.uniform")
    assert "policyengine_us.model_api.all_of_variables" in modules.star_binds(
        "policyengine_us.model_api", "all_of_variables", user
    )


def test_transitional_start_month_hash_is_a_draw_helper():
    module = (
        "policyengine_us.variables.gov.usda.snap.eligibility.work_requirements."
        "is_receiving_unemployment_compensation"
    )
    helpers = package_scan().helpers
    assert f"{module}.legacy_start_month_index" in helpers
    assert f"{module}.stored_start_month_index" in helpers
    assert f"{module}.situation_start_month_index" not in helpers
    assert f"{module}.start_month_supplied" not in helpers
    assert "policyengine_us.system._file_sha256" not in helpers
    assert (
        "policyengine_us.tools.taxsim.generate_federal_tax_history_reference.sha256"
        not in helpers
    )


def test_package_draws_nothing_outside_the_allowlists():
    violations, _ = check_allowlists(package_scan().counts, RATCHET, EXEMPT)
    assert not violations, (
        "The model must not draw, sample, shuffle or hash entities to a "
        "pseudo-random value while a simulation is built or run "
        "(policyengine-core#500). Draw in the dataset build and store the "
        "draw as an input variable; the formula then compares it with the "
        "rule, so a rate stays reformable. Draw patterns found:\n"
        + "\n".join(violations)
    )


def test_allowlist_entries_still_match():
    _, stale = check_allowlists(package_scan().counts, RATCHET, EXEMPT)
    assert not stale, (
        "These entries allow more than the package now has. Lower or delete "
        "them, and lower RATCHET_CEILING to match RATCHET:\n" + "\n".join(stale)
    )


def test_package_lookups_stay_within_the_depth_limit():
    exhausted = package_scan().modules.exhausted
    assert not exhausted, (
        f"{len(exhausted)} name lookups nested deeper than MAX_RESOLUTION_DEPTH "
        "and were cut, so what they found may depend on the order modules "
        "were scanned in. Raise the limit. One cut: " + repr(next(iter(exhausted)))
    )


def test_ratchet_only_shrinks():
    total = sum(sum(entries.values()) for entries in RATCHET.values())
    assert total <= RATCHET_CEILING, (
        "RATCHET lists engine-time draws still to move into the data. Draw "
        "a new stochastic input in the dataset build instead of adding it."
    )


def _is_offline(name: str) -> bool:
    return _matches(name, OFFLINE_MODULES)


@pytest.mark.parametrize(
    "source",
    [
        "import policyengine_us.tools.taxsim.generate_federal_tax_history_reference\n",
        "from policyengine_us.tools.taxsim import generate_federal_tax_history_reference\n",
        "from .taxsim import generate_federal_tax_history_reference\n",
        "import importlib\n"
        "importlib.import_module('policyengine_us.tools.taxsim.generate_federal_tax_history_reference')\n",
        "from importlib import import_module as load\n"
        "load('.taxsim', package='policyengine_us.tools')\n",
        "__import__('policyengine_us.tools.taxsim')\n",
        "import importlib\n"
        "importlib.import_module(name='policyengine_us.tools.taxsim')\n",
        "import importlib\nimportlib.import_module('.taxsim', 'policyengine_us.tools')\n",
        "__import__('policyengine_us.tools', fromlist=['taxsim'])\n",
        "__import__('taxsim', globals(), locals(), [], 1)\n",
    ],
)
def test_offline_import_check_sees_each_import_form(source):
    imports = analyse(source, package="policyengine_us.tools").imports
    assert any(_is_offline(name) for _, name in imports)


@pytest.mark.parametrize(
    "source, offline",
    [
        (
            "from importlib import import_module\nimport_module('..taxsim', __name__)\n",
            True,
        ),
        ("__import__('taxsim', {'__name__': __name__}, None, [], 1)\n", True),
        # helper is a module, not a package: Python looks for helper.taxsim.
        (
            "from importlib import import_module\nimport_module('.taxsim', __name__)\n",
            False,
        ),
    ],
)
def test_offline_import_check_resolves_against_the_modules_name(source, offline):
    imports = analyse(
        source,
        module="policyengine_us.tools.helper",
        package="policyengine_us.tools",
    ).imports
    assert any(_is_offline(name) for _, name in imports) is offline


def test_model_never_imports_offline_modules():
    importers = [
        f"{relative}:{line}"
        for relative, module, _, _ in package_modules()
        if not _is_offline(module)
        for line, name in package_scan().imports[relative]
        if _is_offline(name)
    ]
    assert not importers, (
        "Offline modules are exempt from the draw check only because the "
        "model never imports them:\n" + "\n".join(importers)
    )
