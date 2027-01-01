"""The state-machine backend finds Core's code wherever Core defines it.

The Social Security state-machine test compiles selected Core methods from
Core's source files. A Core class may inherit a method from a base class in
another module, and a module-level name that method reads may live in that
other module too, so the backend follows each class's inheritance to the file
that defines each method and name. These checks use small modules written to
a temporary folder, standing in for a split Core class, and then set up the
backend with the installed Core.
"""

from __future__ import annotations

import ast
import importlib
import importlib.util
import sys
import types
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

FIXTURE_MODULE_SOURCES = {
    "fixture_core_base": dedent(
        """
        from fixture_decorators import passes_through

        SHARED_LIMIT = "defined in the base module"


        def _helper():
            return "from the base module"


        @passes_through
        def _decorated():
            return "decorated in the base module"


        class Base:
            def shared(self):
                return _helper()

            def overridden(self):
                return "from the base class"
        """
    ),
    "fixture_core_main": dedent(
        """
        from fixture_core_base import Base
        from fixture_other_values import IMPORTED_ONLY, SHARED_LIMIT


        class Main(Base):
            def own(self):
                return "from the main module"

            def overridden(self):
                return "from the class that overrides it"
        """
    ),
    # A builder whose method calls a simulation's method, and a simulation
    # whose methods call others, as Core's do.
    "fixture_core_builder": dedent(
        """
        class Builder:
            def build(self, simulation):
                simulation._adopt("populations")
                if simulation.never:
                    simulation._only_in_a_later_core()
                return simulation


        class Made:
            never = False

            def calculate(self):
                return self._first_step() + f" for {self.count} people"

            def _first_step(self):
                return self._second_step() + " then the first step"

            def _second_step(self):
                return "Core's second step"

            def _adopt(self, populations):
                self.label = populations

            @property
            def label(self):
                return self._label

            @label.setter
            def label(self, value):
                self._label = "adopted " + value

            @property
            def count(self):
                return "Core's count of"

            def unused(self):
                return "never copied"
        """
    ),
    # Outside the walk: its name doesn't start with the prefix the tests pass.
    "fixture_other_values": dedent(
        """
        SHARED_LIMIT = "defined outside the walk"
        IMPORTED_ONLY = "defined outside the walk, imported by the main module"
        """
    ),
    # Outside the walk too: a decorator in another module, as a Core function
    # may be wrapped by one.
    "fixture_decorators": dedent(
        """
        import functools


        def passes_through(function):
            @functools.wraps(function)
            def wrapper(*args, **kwargs):
                return function(*args, **kwargs)

            return wrapper
        """
    ),
}


@pytest.fixture
def fixture_core_modules(tmp_path, monkeypatch):
    """A class in one module that inherits a method from another module.

    Each test imports its own copies, although the tests run in one process,
    and the fixture removes them from ``sys.modules`` afterwards.
    """
    for module_name, source in FIXTURE_MODULE_SOURCES.items():
        (tmp_path / f"{module_name}.py").write_text(source)
    monkeypatch.syspath_prepend(str(tmp_path))
    for module_name in FIXTURE_MODULE_SOURCES:
        monkeypatch.delitem(sys.modules, module_name, raising=False)
    try:
        main_module = importlib.import_module("fixture_core_main")
        base_module = importlib.import_module("fixture_core_base")
        yield main_module, base_module
    finally:
        for module_name in FIXTURE_MODULE_SOURCES:
            sys.modules.pop(module_name, None)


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


def test_takes_an_overridden_method_from_the_class_that_overrides_it(
    fixture_core_modules,
):
    main_module, _ = fixture_core_modules
    main_file = Path(main_module.__file__)

    nodes_by_file = backend_module.core_function_nodes(
        main_module.Main, ("overridden",), module_prefix="fixture_core_"
    )

    assert list(nodes_by_file) == [main_file]
    assert [node.name for node in nodes_by_file[main_file]] == ["overridden"]

    members = backend_module.execute_core_members(
        main_module.Main, ("overridden",), {}, module_prefix="fixture_core_"
    )

    assert members["overridden"](object()) == "from the class that overrides it"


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


def test_prefers_the_defining_module_then_an_importing_one_then_the_fallback(
    fixture_core_modules,
):
    main_module, base_module = fixture_core_modules
    walked_modules = backend_module.core_modules(
        (main_module.Main,), module_prefix="fixture_core_"
    )
    core_attribute = backend_module.core_attribute
    fallback = types.SimpleNamespace(ONLY_ON_FALLBACK="from the fallback")

    # The main module comes first in the walk but only imports SHARED_LIMIT.
    assert main_module.SHARED_LIMIT == "defined outside the walk"
    assert (
        core_attribute("SHARED_LIMIT", walked_modules, fallback)
        == "defined in the base module"
    )
    assert (
        core_attribute("IMPORTED_ONLY", walked_modules, fallback)
        == "defined outside the walk, imported by the main module"
    )
    assert (
        core_attribute("ONLY_ON_FALLBACK", walked_modules, fallback)
        == "from the fallback"
    )
    assert core_attribute("NOWHERE", walked_modules, fallback, None) is None
    with pytest.raises(AttributeError):
        core_attribute("NOWHERE", walked_modules, fallback)


def test_finds_the_file_that_defines_a_decorated_function(fixture_core_modules):
    _, base_module = fixture_core_modules
    decorators_module = sys.modules["fixture_decorators"]
    assert base_module._decorated.__code__.co_filename == decorators_module.__file__

    assert backend_module.core_function_source(base_module, "_decorated") == Path(
        base_module.__file__
    )


def test_copies_a_method_that_a_copied_method_calls(fixture_core_modules):
    builder_module = importlib.import_module("fixture_core_builder")
    Builder, Made = builder_module.Builder, builder_module.Made

    class StandInBuilder:
        pass

    class StandInMade:
        never = False

        def __init__(self):
            self.count = 3

        def _second_step(self):
            return "the stand-in's second step"

    stand_ins = {Builder: StandInBuilder, Made: StandInMade}
    copied = {Builder: ("build",), Made: ("calculate",)}
    namespace = {}
    for core_class, names in copied.items():
        members = backend_module.execute_core_members(
            core_class, names, namespace, module_prefix="fixture_core_"
        )
        for name, member in members.items():
            setattr(stand_ins[core_class], name, member)

    added = backend_module.copy_members_the_copies_use(
        stand_ins,
        copied,
        namespace,
        module_prefix="fixture_core_",
        stand_in_file=Path(__file__),
    )

    # What the copies call, and what that calls in turn, with the property's
    # setter; not the stand-in's own method, a value it sets on its
    # instances, a method nothing calls, or one Core doesn't define.
    assert sorted(added[Made]) == ["_adopt", "_first_step", "label"]
    assert added[Builder] == []
    made = StandInBuilder().build(StandInMade())
    assert made.label == "adopted populations"
    assert made.calculate() == (
        "the stand-in's second step then the first step for 3 people"
    )
    assert not hasattr(StandInMade, "unused")
    assert not hasattr(StandInMade, "_only_in_a_later_core")
    assert "_adopt" not in namespace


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


def test_a_backend_sets_up_while_another_is_open():
    core_package = Path(core_simulation.__file__).resolve().parents[1]

    first_backend = backend_module.Backend()
    try:
        second_backend = backend_module.Backend()
        try:
            compiled_from = Path(second_backend.Simulation.clone.__code__.co_filename)
            assert compiled_from.resolve().is_relative_to(core_package)
        finally:
            second_backend.close()
    finally:
        first_backend.close()

    assert sys.modules["policyengine_core.simulations.simulation"] is core_simulation


def test_the_stand_ins_take_precedence_when_core_has_the_frames_module(monkeypatch):
    # Core before the split of simulation.py has no _frames module; the
    # stand-ins must still win over any value copied from Core's modules.
    monkeypatch.setattr(backend_module, "CORE_HAS_FRAMES_MODULE", True)
    monkeypatch.setattr(
        core_simulation, "_CachedCalculation", "Core's own class", raising=False
    )

    backend = backend_module.Backend()
    try:
        compiled_globals = backend.Simulation.clone.__globals__
        assert compiled_globals["_CachedCalculation"] is backend.Simulation
        assert compiled_globals["_dependency_recordings_open"]() is False
        assert compiled_globals["_count_dependency_recording"]("a change") is None
    finally:
        backend.close()
