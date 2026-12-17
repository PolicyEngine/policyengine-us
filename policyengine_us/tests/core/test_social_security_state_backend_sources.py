"""The state-machine backend finds Core's code wherever Core defines it.

The Social Security state-machine test compiles selected Core methods from
Core's source files. A Core class may inherit a method from a base class in
another module, and a module-level name that method reads may live in that
other module too, so the backend follows each class's inheritance to the file
that defines each method and name. These checks use two small modules written
to a temporary folder, standing in for a split Core class, and then set up
the backend with the installed Core.
"""

from __future__ import annotations

import ast
import importlib
import importlib.util
import sys
from pathlib import Path
from textwrap import dedent

import pytest
from policyengine_core.simulations import simulation as core_simulation


def load_backend_module():
    """The backend helper, loaded by path as the state-machine test loads it."""
    spec = importlib.util.spec_from_file_location(
        "_social_security_state_backend",
        Path(__file__).with_name("_social_security_state_backend.py"),
    )
    backend_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(backend_module)
    return backend_module


backend_module = load_backend_module()

BASE_MODULE_SOURCE = dedent(
    """
    def _helper():
        return "from the base module"


    class Base:
        def shared(self):
            return _helper()
    """
)
MAIN_MODULE_SOURCE = dedent(
    """
    from fixture_core_base import Base


    class Main(Base):
        def own(self):
            return "from the main module"
    """
)


@pytest.fixture
def fixture_core_modules(tmp_path, monkeypatch):
    """A class in one module that inherits a method from another module.

    Each test imports its own copies, although both tests run in one process.
    """
    (tmp_path / "fixture_core_base.py").write_text(BASE_MODULE_SOURCE)
    (tmp_path / "fixture_core_main.py").write_text(MAIN_MODULE_SOURCE)
    monkeypatch.syspath_prepend(str(tmp_path))
    for module_name in ("fixture_core_base", "fixture_core_main"):
        monkeypatch.delitem(sys.modules, module_name, raising=False)
    main_module = importlib.import_module("fixture_core_main")
    base_module = importlib.import_module("fixture_core_base")
    return main_module, base_module


def test_finds_a_method_defined_on_a_base_class_in_another_module(
    fixture_core_modules,
):
    main_module, base_module = fixture_core_modules
    base_file = Path(base_module.__file__)
    main_file = Path(main_module.__file__)

    nodes_by_file = backend_module.core_function_nodes(
        main_module.Main, ("shared", "own"), module_prefix="fixture_core_"
    )

    assert list(nodes_by_file) == [base_file, main_file]
    assert [type(node) for node in nodes_by_file[base_file]] == [ast.FunctionDef]
    assert [node.name for node in nodes_by_file[base_file]] == ["shared"]
    assert [node.name for node in nodes_by_file[main_file]] == ["own"]

    members = backend_module.execute_core_members(
        main_module.Main, ("shared", "own"), {}, module_prefix="fixture_core_"
    )

    assert members["shared"].__code__.co_filename == str(base_file)
    assert members["own"].__code__.co_filename == str(main_file)


def test_names_the_class_and_method_when_no_class_in_the_walk_defines_it(
    fixture_core_modules,
):
    main_module, _ = fixture_core_modules

    with pytest.raises(LookupError, match="Main.*missing"):
        backend_module.core_function_nodes(
            main_module.Main, ("own", "missing"), module_prefix="fixture_core_"
        )


def test_reads_a_module_level_name_from_the_module_that_defines_it(
    fixture_core_modules,
):
    main_module, base_module = fixture_core_modules
    assert not hasattr(main_module, "_helper")

    walked_modules = backend_module.core_modules(
        (main_module.Main,), module_prefix="fixture_core_"
    )

    assert list(walked_modules) == [main_module, base_module]
    assert (
        backend_module.core_attribute("_helper", walked_modules, main_module)
        is base_module._helper
    )


def test_the_backend_sets_up_and_closes_with_the_installed_core():
    core_package = Path(core_simulation.__file__).resolve().parents[1]

    backend = backend_module.Backend()
    try:
        compiled_from = Path(backend.Simulation.clone.__code__.co_filename)
        assert compiled_from.resolve().is_relative_to(core_package)
        assert sys.modules["policyengine_core.simulations.simulation"] is not (
            core_simulation
        )
    finally:
        backend.close()

    assert sys.modules["policyengine_core.simulations.simulation"] is core_simulation
