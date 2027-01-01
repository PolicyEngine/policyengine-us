"""Small storage backend for the Social Security input state machine.

The country is intentionally never imported. Core's selected source bodies
implement every write, builder, copy, replay, extraction and dump route below;
the US module's complete function bodies implement the hooks. Entity and
variable descriptors, dataset construction, and disk dump bytes are synthetic.
Periods, memory storage, store history, sequence numbers, dependency drops,
eviction and period helpers use Core itself. This tests input semantics and
Core's source selection, not country benefit formulas or full-model performance. A reported -> base -> public formula chain exercises
cache invalidation and scored-year factors. The synthetic uprating index
doubles each year so source changes have exact reader values.

Remaining Core substitutions are limited to fixture plumbing:
- Holder.__init__ and default_array construct one-person float arrays in
  memory; create_disk_storage supplies the JSON-backed Disk used only by
  dump/restore.
- Population construction, get_holder and clone provide one person and one
  household. System descriptors and parameters replace country legislation.
- Simulation.__init__, build_from_populations, get_holder and
  get_variable_population attach those populations. calculate provides its
  single-thread fast-cache entry point, _run_formula defines the tiny
  reported/base/public chain, _cast_formula_result converts float arrays,
  _check_period_consistency accepts exact annual reads, and _check_for_cycle
  skips tracing for this acyclic chain. check_macro_cache returns False;
  subsample is unsupported because the fixture contains one person.
- Builder entity registration/declaration and membership methods only create
  that one-person situation; _get_person_count and check_type reflect its
  fixed shape. Dataset.load supplies the tiny dictionary input payload.
  get_parameter returns the fixture's doubling uprating index.
- Dumper _dump_entity/_restore_entity/_restore_count replace entity
  serialization only; Disk replaces OnDiskStorage's physical bytes. Public
  dump/restore bodies, holder provenance, memory tiers and source
  restoration remain Core/US code.
"""

from __future__ import annotations

import ast
import copy
import importlib.util
import inspect
import json
import logging
import operator
import os
import sys
import types
import warnings
from contextlib import ExitStack, nullcontext
from contextvars import ContextVar
from dataclasses import dataclass
from enum import Enum
from functools import cache, lru_cache, wraps
from pathlib import Path
from unittest.mock import patch
from weakref import WeakKeyDictionary, ref

import numpy as np
from policyengine_core import commons, periods
from policyengine_core.data_storage.in_memory_storage import InMemoryStorage
from policyengine_core.data_storage.store_history import (
    StoreHistory,
    _period_from_storage_key,
    advance_sequence_past,
    next_sequence_number,
)
from policyengine_core.errors import ParameterNotFoundError
from policyengine_core.holders import helpers as core_helpers_module
from policyengine_core.holders import holder as core_holder
from policyengine_core.periods import Period
from policyengine_core.populations import population as core_population
from policyengine_core.simulations import simulation as core_simulation
from policyengine_core.simulations import simulation_builder as core_builder
from policyengine_core.tools import simulation_dumper as core_dumper_module


as_period = periods.period

CORE_PACKAGE = "policyengine_core"
# Core's modules as this helper loads them. An open Backend replaces some of
# them in sys.modules with fixture modules that have no source file, so a
# Backend set up while another is open reads Core's own modules from here.
CORE_MODULES_AT_IMPORT = {
    module_name: module
    for module_name, module in sys.modules.items()
    if module_name.startswith(CORE_PACKAGE)
}
# The planned split of Core's simulation.py, the third pull request that
# policyengine-core issue 793 lists, moves dependency recording into this
# module; no Core release has it yet. This module name and the three
# stand-ins in Backend._setup are the names that split is planned to use:
# update them if its pull request uses others. Looked up once, when this
# helper loads, because an open Backend replaces Core's modules in
# sys.modules, where find_spec then fails.
CORE_HAS_FRAMES_MODULE = (
    importlib.util.find_spec("policyengine_core.simulations._frames") is not None
)
NO_DEFAULT = object()


ROOT = Path(__file__).resolve().parents[2]
COMPONENTS = (
    "social_security_retirement",
    "social_security_disability",
    "social_security_survivors",
    "social_security_dependents",
)


@lru_cache(maxsize=None)
def source_tree(source):
    return ast.parse(source.read_text())


@lru_cache(maxsize=None)
def compiled_nodes(source, names, class_name=None):
    """Cache code, never live functions or their mutable fixture namespaces."""
    tree = source_tree(source)
    if class_name:
        tree = next(
            n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == class_name
        )
    nodes = [
        next(
            n
            for n in tree.body
            if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == name
        )
        for name in names
    ]
    return compile_nodes(source, nodes)


def compile_nodes(source, nodes):
    """Compile definitions taken from ``source``, under its file name."""
    future = ast.ImportFrom(
        module="__future__", names=[ast.alias(name="annotations")], level=0
    )
    code = ast.fix_missing_locations(ast.Module(body=[future, *nodes], type_ignores=[]))
    return compile(code, str(source), "exec")


def execute(source, names, namespace, class_name=None):
    """Execute selected, unmodified source bodies in a fresh namespace."""
    exec(compiled_nodes(source, tuple(names), class_name), namespace)
    return {name: namespace[name] for name in names}


def walked_classes(core_class, module_prefix=CORE_PACKAGE):
    """``core_class`` and each class it inherits from that the package named
    by ``module_prefix`` defines, in method resolution order."""
    return tuple(
        cls for cls in core_class.__mro__ if cls.__module__.startswith(module_prefix)
    )


def loaded_module(module_name):
    """The module ``module_name``: one of Core's as loaded with this helper,
    any other as loaded now."""
    if module_name in CORE_MODULES_AT_IMPORT:
        return CORE_MODULES_AT_IMPORT[module_name]
    return sys.modules[module_name]


def class_source(cls):
    """The file of the module that defines ``cls``."""
    return Path(loaded_module(cls.__module__).__file__)


def defined_method(cls, name):
    """The node of method ``name`` in the first top-level class of ``cls``'s
    module file that is named like ``cls`` and defines it, else None."""
    for statement in source_tree(class_source(cls)).body:
        if isinstance(statement, ast.ClassDef) and statement.name == cls.__name__:
            for node in statement.body:
                if isinstance(node, ast.FunctionDef) and node.name == name:
                    return node
    return None


def core_function_nodes(core_class, names, module_prefix=CORE_PACKAGE):
    """Each Core method in ``names``, from the file of the first class in
    ``core_class``'s inheritance that defines it.

    A split Core class may inherit a method from a base class in another
    module. Returns each file's method nodes, in the order of ``names``.
    Reading files rather than live functions compiles Core's own code even
    where policyengine-us replaces a method on the class.
    """
    classes = walked_classes(core_class, module_prefix)
    nodes_by_file = {}
    for name in names:
        for cls in classes:
            node = defined_method(cls, name)
            if node is not None:
                nodes_by_file.setdefault(class_source(cls), []).append(node)
                break
        else:
            raise LookupError(
                f"No class that {core_class.__module__}.{core_class.__qualname__}"
                f" is or inherits from in {module_prefix} defines the method"
                f" {name!r}"
            )
    return nodes_by_file


@lru_cache(maxsize=None)
def compiled_core_members(core_class, names, module_prefix=CORE_PACKAGE):
    """Code for each file's methods from ``core_function_nodes``."""
    return tuple(
        compile_nodes(source, nodes)
        for source, nodes in core_function_nodes(
            core_class, names, module_prefix
        ).items()
    )


def execute_core_members(core_class, names, namespace, module_prefix=CORE_PACKAGE):
    """Execute Core's methods ``names`` of ``core_class``, each from the file
    that defines it, in ``namespace``."""
    names = tuple(names)
    for code in compiled_core_members(core_class, names, module_prefix):
        exec(code, namespace)
    return {name: namespace[name] for name in names}


def class_body(cls):
    """The statements of the first top-level class of ``cls``'s module file
    that is named like ``cls``, else an empty list."""
    for statement in source_tree(class_source(cls)).body:
        if isinstance(statement, ast.ClassDef) and statement.name == cls.__name__:
            return statement.body
    return []


def member_nodes(cls, name):
    """Every definition of the method or property ``name`` in ``cls``'s own
    body: a property with a setter has two."""
    return [
        node
        for node in class_body(cls)
        if isinstance(node, ast.FunctionDef) and node.name == name
    ]


def defining_class(core_class, name, module_prefix=CORE_PACKAGE):
    """The first class in ``core_class``'s inheritance in the package named
    by ``module_prefix`` that defines ``name``, else None."""
    for cls in walked_classes(core_class, module_prefix):
        if member_nodes(cls, name):
            return cls
    return None


def attribute_names(nodes):
    """Each name that ``nodes`` read as an attribute of anything, such as
    ``_adopt`` in ``self._adopt()`` or in ``simulation._adopt()``."""
    return {
        child.attr
        for node in nodes
        for child in ast.walk(node)
        if isinstance(child, ast.Attribute)
    }


@lru_cache(maxsize=None)
def names_set_on_instances(source, class_name):
    """Each name that a method of a class called ``class_name`` in ``source``
    assigns as ``self.<name>``, at any depth of the file."""
    names = set()
    for node in ast.walk(source_tree(source)):
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            for child in ast.walk(node):
                targets = []
                if isinstance(child, ast.Assign):
                    targets = child.targets
                elif isinstance(child, (ast.AnnAssign, ast.AugAssign)):
                    targets = [child.target]
                names.update(
                    target.attr
                    for target in targets
                    if isinstance(target, ast.Attribute)
                    and isinstance(target.value, ast.Name)
                    and target.value.id == "self"
                )
    return frozenset(names)


def copy_members_the_copies_use(
    stand_ins, copied, namespace, module_prefix=CORE_PACKAGE, stand_in_file=None
):
    """Copy Core's methods and properties that the copied methods use.

    ``stand_ins`` maps each Core class to the fixture class that stands for
    it, and ``copied`` maps a Core class to the names of the methods already
    copied from it. A copied method uses a name it reads as an attribute of
    anything, because a method of one class calls another class's method
    through an object it holds. Each name that the Core class, or a class it
    inherits from, defines as a method or property, and that its stand-in
    lacks, is compiled from Core's file into ``namespace`` and set on the
    stand-in, and what it uses is copied in turn, until nothing is missing.
    A name the stand-in's own methods set on its instances is left out, as a
    copied property would take the place of that value; ``stand_in_file`` is
    the file that defines the stand-ins, this one if not given. So is a name
    the installed Core doesn't define, and one whose definition can't be
    made in ``namespace`` because a decorator or default value reads a name
    it lacks: a copied method that calls it then stops with the
    ``AttributeError`` that names it. Returns the names copied onto each
    stand-in, by Core class.
    """
    stand_in_file = Path(__file__) if stand_in_file is None else stand_in_file
    added = {core_class: [] for core_class in stand_ins}
    to_read = [
        (core_class, name) for core_class, names in copied.items() for name in names
    ]
    read = set()
    while to_read:
        core_class, name = to_read.pop()
        if (core_class, name) in read:
            continue
        read.add((core_class, name))
        owner = defining_class(core_class, name, module_prefix)
        if owner is None:
            continue
        for used in sorted(attribute_names(member_nodes(owner, name))):
            for other_class, stand_in in stand_ins.items():
                if hasattr(stand_in, used) or used in names_set_on_instances(
                    stand_in_file, stand_in.__name__
                ):
                    continue
                used_owner = defining_class(other_class, used, module_prefix)
                if used_owner is None:
                    continue
                # A module-level value of the same name stays as it was.
                earlier = namespace.get(used, NO_DEFAULT)
                try:
                    exec(
                        compile_nodes(
                            class_source(used_owner), member_nodes(used_owner, used)
                        ),
                        namespace,
                    )
                    member = namespace[used]
                except NameError:
                    continue
                finally:
                    if earlier is NO_DEFAULT:
                        namespace.pop(used, None)
                    else:
                        namespace[used] = earlier
                setattr(stand_in, used, member)
                added[other_class].append(used)
                to_read.append((other_class, used))
    return added


def core_modules(core_classes, module_prefix=CORE_PACKAGE):
    """The module of every class in the inheritance of ``core_classes``, in
    method resolution order, each once."""
    return tuple(
        dict.fromkeys(
            loaded_module(cls.__module__)
            for core_class in core_classes
            for cls in walked_classes(core_class, module_prefix)
        )
    )


def bound_names(target):
    """Names an assignment target binds."""
    if isinstance(target, ast.Name):
        return [target.id]
    if isinstance(target, (ast.Tuple, ast.List)):
        return [name for element in target.elts for name in bound_names(element)]
    if isinstance(target, ast.Starred):
        return bound_names(target.value)
    return []


@lru_cache(maxsize=None)
def module_level_names(source):
    """Names that the module-level functions, classes and assignments of
    ``source`` define; imported names are not among them."""
    names = set()
    for statement in source_tree(source).body:
        if isinstance(statement, (ast.FunctionDef, ast.ClassDef)):
            names.add(statement.name)
        elif isinstance(statement, ast.Assign):
            for target in statement.targets:
                names.update(bound_names(target))
        elif isinstance(statement, ast.AnnAssign):
            names.update(bound_names(statement.target))
    return frozenset(names)


def core_attribute(name, modules, fallback, default=NO_DEFAULT):
    """``name`` from the first of ``modules`` that defines it, else from the
    first that imports it, else from ``fallback``.

    A module-level name a split Core method reads may move with the method,
    and the module it left may stop importing it. With ``default``, a name
    no module has gives ``default``; without it, ``AttributeError``.
    """
    for module in modules:
        if name in module_level_names(Path(module.__file__)) and name in vars(module):
            return vars(module)[name]
    for module in modules:
        if name in vars(module):
            return vars(module)[name]
    if default is NO_DEFAULT:
        return getattr(fallback, name)
    return getattr(fallback, name, default)


def core_function_source(module, name):
    """The file that defines the module-level function ``module.name``."""
    return Path(inspect.getsourcefile(inspect.unwrap(getattr(module, name))))


def own_parameters(system):
    """spm's ``parameters_without_detaching`` for a system without its
    copy-on-write barrier."""
    return getattr(system, "parameters", None)


@lru_cache(maxsize=None)
def compiled_definitions(source):
    """Every assignment, class and function of a module, without its imports."""
    tree = source_tree(source)
    body = [
        n
        for n in tree.body
        if isinstance(n, (ast.Assign, ast.AnnAssign, ast.ClassDef, ast.FunctionDef))
    ]
    return compile_nodes(source, body)


class Disk:
    """Tiny on-disk adapter used by unchanged public Core dump functions."""

    def __init__(self, storage_dir, **kwargs):
        self.storage_dir = str(storage_dir)
        self.values = {}
        Path(storage_dir).mkdir(exist_ok=True)

    def put(self, value, period):
        Path(self.storage_dir, f"default_{period}.npy").write_text(
            json.dumps(np.asarray(value).tolist())
        )

    def restore(self):
        self.values = {
            as_period(path.stem.removeprefix("default_")): np.array(
                json.loads(path.read_text())
            )
            for path in Path(self.storage_dir).glob("*.npy")
        }

    def get_known_periods(self):
        return list(self.values)

    def get(self, period):
        return self.values[as_period(period)]


class Backend:
    """Install the unchanged hooks around unchanged Core routes in isolation."""

    def __init__(self, *, cache_blacklist=(), variables_to_drop=()):
        self.stack = ExitStack()
        self.cache_blacklist = tuple(cache_blacklist)
        self.variables_to_drop = tuple(variables_to_drop)
        try:
            self._setup()
        except BaseException:
            self.stack.close()
            raise

    def _setup(self):
        cache_blacklist = self.cache_blacklist
        variables_to_drop = self.variables_to_drop
        # Module-level functions the selected bodies call, each compiled from
        # the file that defines it.
        core_functions = ("_end_order", "_latest_input_key", "_uprating_index_value")
        function_sources = {
            name: core_function_source(core_simulation, name) for name in core_functions
        }
        # Later Core releases split these classes over base classes in other
        # modules, and move module-level names with the methods that use them.
        # Read names from every module the classes' inheritance reaches.
        walked_modules = tuple(
            dict.fromkeys(
                (
                    *core_modules(
                        (
                            core_holder.Holder,
                            core_simulation.Simulation,
                            core_builder.SimulationBuilder,
                        )
                    ),
                    *(
                        loaded_module(
                            inspect.unwrap(getattr(core_simulation, name)).__module__
                        )
                        for name in core_functions
                    ),
                    core_holder,
                    core_simulation,
                    core_builder,
                )
            )
        )

        def core_value(name, *default):
            """``name`` from the Core module that defines it, else as
            simulation.py has it."""
            return core_attribute(name, walked_modules, core_simulation, *default)

        calculation_frames = core_value("_calculation_frames")
        formula_simulation = core_value("_formula_simulation")
        branch_clone = core_value("_branch_clone")
        BranchClone = core_value("_BranchClone")

        person = types.SimpleNamespace(key="person", plural="people", is_person=True)
        member = types.SimpleNamespace(
            key="member", plural="members", max=None, subroles=None
        )
        household = types.SimpleNamespace(
            key="household",
            plural="households",
            is_person=False,
            roles=(member,),
            flattened_roles=(member,),
        )

        class Holder:
            _conversion_inputs = frozenset()

            def __init__(self, population, name):
                self.population = population
                self.simulation = population.simulation
                self.variable = self.simulation.tax_benefit_system.get_variable(name)
                self._memory_storage = InMemoryStorage(is_eternal=False)
                self._disk_storage = None
                self._on_disk_storable = False
                self._do_not_store = name in (
                    self.simulation.memory_config.variables_to_drop
                )

            def _storage_period(self, period):
                return as_period(period)

            def default_array(self):
                return np.zeros(1)

            def _get_array_from_storage(self, period, branch_name="default"):
                return self._memory_storage.get(period, branch_name)

            def get_array(self, period, branch_name="default"):
                branch = self._branch_storing(period, branch_name)
                return (
                    None
                    if branch is None
                    else self._get_array_from_storage(period, branch)
                )

            def get_known_periods(self):
                return list(
                    dict.fromkeys(
                        p for _, p in self._memory_storage.get_known_branch_periods()
                    )
                )

            def create_disk_storage(self, directory, preserve=True):
                return Disk(Path(directory) / self.variable.name)

        class Population:
            def __init__(self, entity, simulation=None):
                self.entity = entity
                self.simulation = simulation
                self._holders = {}
                self.count = 1
                self.ids = np.array([1])
                self.members_entity_id = np.array([0])

            def get_holder(self, name):
                if not self.entity.is_person:
                    raise ValueError("All fixture variables belong to people")
                if name not in self._holders:
                    self._holders[name] = Holder(self, name)
                return self._holders[name]

            def stored_definition(self, variable):
                # The fixture never replaces a variable's definition.
                return variable

            def clone(self, simulation, *args, **kwargs):
                clone = Population(self.entity, simulation)
                clone._holders = {
                    name: holder.clone(clone, **kwargs)
                    for name, holder in self._holders.items()
                }
                return clone

        class System:
            _social_security_input_compatibility = True
            person_entity = person
            group_entities = [household]
            data_modified = False
            auto_carry_over_input_variables = True

            def preprocess_situation(self, situation, default_period=None):
                # Core's build_from_entities calls this country hook before
                # building a situation (policyengine-core PR 600); the
                # fixture's one-person situation needs no groups filled in.
                return situation

            def __init__(self):
                self.cache_blacklist = list(cache_blacklist)
                self.variables = {
                    name: types.SimpleNamespace(
                        name=name,
                        entity=person,
                        definition_period="year",
                        is_neutralized=False,
                        value_type=float,
                        dtype=np.dtype("float64"),
                        set_input=None,
                        end=None,
                        requires_computation_after=None,
                        defined_for=None,
                        uprating="fixture_index",
                        calculate_output=None,
                        quantity_type="flow",
                        check_uprating_value_type=lambda: None,
                        is_input_variable=lambda name=name: (
                            name.endswith("_reported")
                            or name
                            in (
                                "independent_input",
                                "raw_seed",
                                "early_derived",
                                "late_derived",
                            )
                        ),
                    )
                    for name in (
                        "independent_input",
                        "raw_seed",
                        "early_derived",
                        "late_derived",
                        "unrelated_formula",
                        *COMPONENTS,
                        *(f"{name}_reported" for name in COMPONENTS),
                        *(f"{name}_base" for name in COMPONENTS),
                    )
                }

            def instantiate_entities(self):
                return {
                    entity.key: Population(entity) for entity in (person, household)
                }

            def get_variable(self, name, **kwargs):
                return self.variables[name]

            def entities_plural(self):
                return ["people", "households"]

            def clone(self):
                return self

            def parameters(self, *args):
                return types.SimpleNamespace(gov=types.SimpleNamespace(abolitions={}))

        system = System()
        # From Core 3.49.22 build_from_entities checks each buffered input
        # against the definition its population's entity gives, before it
        # installs the population (policyengine-core PR 829).
        person.get_variable = household.get_variable = system.get_variable

        class Simulation:
            _open_frames = None
            default_role = "member"
            default_input_period = "2024"
            default_calculation_period = "2024"
            # From Core 3.39.0 the selected bodies read Simulation.read_only.
            # This fixture never makes a simulation read-only.
            read_only = False
            # From Core 3.41.0 clone and get_branch pass on the current-law
            # values supplied for a simulation; this fixture supplies none.
            _supplied_current_law = None

            def __init__(self, tax_benefit_system=None, populations=None, **kwargs):
                self.tax_benefit_system = tax_benefit_system or system
                self._user_input_keys = set()
                self._user_input_contexts = []
                self._inputs_set = 0
                self._input_epoch = 0
                self._store_history = None
                self._requested_variables = None
                self._calculations_started = 0
                self._calculations_in_flight = 0
                self.input_variables = []
                self.parent_branch = None
                self.branch_name = "default"
                self.branches = {}
                self._data_storage_dir = None
                self._storage_dir_parent = None
                self.invalidated_caches = set()
                self._fast_cache = {}
                self.start_instant = None
                self.opt_out_cache = bool(cache_blacklist)
                self.memory_config = types.SimpleNamespace(
                    variables_to_drop=set(variables_to_drop),
                    priority_variables=set(self.tax_benefit_system.variables),
                )
                self.trace = False
                self.fail_after_store = False
                self.build_from_populations(
                    populations or self.tax_benefit_system.instantiate_entities()
                )
                if kwargs.get("situation") is not None:
                    # Country constructor plumbing uses the same actual Core
                    # builder; no input migration logic lives in this fixture.
                    Builder().build_from_dict(
                        self.tax_benefit_system, kwargs["situation"], simulation=self
                    )

            def build_from_populations(self, populations):
                self.populations = populations
                self.persons = populations["person"]
                for population in populations.values():
                    population.simulation = self

            def get_holder(self, name):
                return self.persons.get_holder(name)

            def get_variable_population(self, name):
                return self.persons

            def subsample(self, *args):
                raise NotImplementedError(
                    "Dataset subsampling is outside this storage backend"
                )

            def calculate(self, name, period):
                # The country-free fixture has no tracer or concurrent
                # formulas. Retain Core's public reader cache behavior while
                # its selected _calculate body supplies the actual value.
                period = as_period(period)
                key = (name, period)
                if key not in self._fast_cache:
                    self._fast_cache[key] = self._calculate(name, period)
                return self._fast_cache[key]

            def _calculate(self, name, period):
                raise AssertionError("Selected Core calculation body was not loaded")

            def check_macro_cache(self, *args):
                return False

            def _check_period_consistency(self, period, variable):
                if period.unit != "year" or period.size != 1:
                    raise ValueError("A compound reader requires an exact source")

            def _check_for_cycle(self, *args):
                pass

            def _run_formula(self, variable, population, period):
                if variable.name == "unrelated_formula":
                    return np.array([77.0])
                if variable.name in COMPONENTS:
                    return self.calculate(f"{variable.name}_base", period) * 2
                if variable.name.endswith("_base"):
                    component = variable.name.removesuffix("_base")
                    return self.calculate(f"{component}_reported", period)
                return None

            def _cast_formula_result(self, array, variable):
                return np.asarray(array, dtype=float)

        class DelegatingSimulation(Simulation):
            def set_input(self, name, period, value):
                super().set_input(name, period, value)
                if self.fail_after_store and name == self.fail_name:
                    self.last_error = RuntimeError(
                        "stored input before intentional setter failure"
                    )
                    raise self.last_error

        class Builder:
            default_period = None

            def __init__(self):
                self.input_buffer = {}
                self.entity_counts = {}
                self.memberships = {}

            def explicit_singular_entities(self, system, values):
                return values

            def get_count(self, plural):
                # Every fixture population has one member.
                return 1

            def register_variable(self, *args):
                pass

            def add_person_entity(self, entity, values):
                self.persons_plural = entity.plural
                for inputs in values.values():
                    for name, dated in inputs.items():
                        self.input_buffer[name] = {
                            str(period): [amount] for period, amount in dated.items()
                        }
                return list(values)

            def add_group_entity(self, *args):
                pass

            def add_default_group_entity(self, *args):
                pass

            def declare_person_entity(self, key, ids):
                self.populations[key].ids = np.asarray(ids)

            def declare_entity(self, key, ids):
                self.populations[key].ids = np.asarray(ids)

            def join_with_persons(self, *args):
                pass

        class Dataset:
            FLAT_FILE = "flat"
            TIME_PERIOD_ARRAYS = "period_arrays"
            data_format = TIME_PERIOD_ARRAYS
            time_period = "2024"

            def __init__(self, values):
                self.values = values

            def load(self):
                return {
                    "person_id": {"2024": [1]},
                    "household_id": {"2024": [1]},
                    "person_household_id": {"2024": [1]},
                    **self.values,
                }

        namespace = dict(
            __name__="policyengine_core.holders.holder",
            __package__="policyengine_core.holders",
            np=np,
            numpy=np,
            periods=periods,
            Period=Period,
            os=os,
            warnings=warnings,
            types=types,
            json=json,
            logging=logging,
            log=logging.getLogger(__name__),
            commons=commons,
            next_sequence_number=next_sequence_number,
            _calculation_frames=calculation_frames,
            _formula_simulation=formula_simulation,
            _branch_clone=branch_clone,
            _BranchClone=BranchClone,
            _note_unobserved_activity=core_value("_note_unobserved_activity"),
            _taint_waiting_frames=core_value("_taint_waiting_frames"),
            _frame_for=core_value("_frame_for"),
            _RERUNS_AFTER_INPUT_CHANGE=core_value("_RERUNS_AFTER_INPUT_CHANGE"),
            nullcontext=nullcontext,
            directory_containing=lambda path: None,
            PreservedUserInput=core_value("PreservedUserInput"),
            StoreHistory=StoreHistory,
            NpEncoder=core_value("NpEncoder"),
            ETERNITY="eternity",
            YEAR="year",
            MONTH="month",
            QuantityType=types.SimpleNamespace(STOCK="stock"),
            Enum=Enum,
            SpiralError=type("SpiralError", (Exception,), {}),
            FullTracer=type("FullTracer", (), {}),
            get_parameter=lambda *args: lambda instant: 2 ** (instant.year - 2023),
            Dataset=Dataset,
            Simulation=Simulation,
            SimulationBuilder=Builder,
            _get_person_count=lambda values: 1,
            check_type=lambda *args: None,
            PeriodMismatchError=ValueError,
            _period_from_storage_key=_period_from_storage_key,
            copy=copy,
            # Core 3.33.13's build_default_simulation checks its count with
            # operator.index.
            operator=operator,
            # Core 3.39.0 adds read-only simulations: its write routes first
            # call refuse_on_read_only, and its calculation routes call
            # make_non_writable for a read-only simulation. Earlier releases
            # have neither name and never look them up.
            refuse_on_read_only=core_value("refuse_on_read_only", None),
            make_non_writable=core_value("make_non_writable", None),
            # Core 3.41.0 builds the current-law copy on demand: clone and
            # get_branch read each simulation's record of where its current-law
            # values come from, which _current_law_source makes on first use.
            _CurrentLawSource=core_value("_CurrentLawSource", None),
            # Core 3.46.0 counts cache reads in a simulation that keeps
            # calculation counts. The fixture keeps none, so _calculate never
            # reads these labels.
            STORED_VALUES=core_value("STORED_VALUES", None),
            RETRY_RESULTS=core_value("RETRY_RESULTS", None),
            # Core 3.48.0 records formula dependencies: _opens_recording_frame
            # decorates _calculate and calculate_add, and clone reads how many
            # recordings are open. The fixture opens none.
            _opens_recording_frame=core_value("_opens_recording_frame", None),
            _open_dependency_recordings=0,
            _note_unrecorded_simulation=core_value("_note_unrecorded_simulation", None),
        )
        if CORE_HAS_FRAMES_MODULE:
            # From the split of Core's simulation.py, the selected bodies ask
            # _frames whether a dependency recording is open, and read whether
            # macro-cache writes have stopped from _CachedCalculation. The
            # fixture opens no recording, and its own Simulation stands in for
            # _CachedCalculation, as it stands in for Simulation before the
            # split. Only an open recording counts changes, which no selected
            # body does today; its stand-in counts nothing in case one does.
            namespace.update(
                _dependency_recordings_open=lambda: False,
                _count_dependency_recording=lambda *args, **kwargs: None,
                _CachedCalculation=Simulation,
            )
        # Later Core releases move parts of these routes into new functions.
        # Take any the fixture doesn't replace from the installed Core.
        for core_module in walked_modules:
            for name, value in vars(core_module).items():
                namespace.setdefault(name, value)
        holder_methods = (
            "clone",
            "_get_array_from_storage",
            "get_array",
            "get_known_periods",
            "get_known_branch_periods",
            "set_input",
            "_set",
            "_to_array",
            "_raise_if_input_contains_nan",
            "_record_store",
            "_record_inputs",
            "_evict_fast_cache",
            "_input_unchanged",
            "_is_input",
            "_has_unnumbered_values",
            "_stored_sequence_number",
            "_storage_period",
            "_stores",
            "put_in_cache",
            "_seed_input_storage",
            "_record_input_storage",
            "_stores_user_input",
            "_readable_branches",
            "_branch_storing",
            "is_derived",
            "get_input_periods",
            "_drop_computed",
            "delete_arrays",
            "_stored_keys",
            "_forget_deleted_inputs",
        )
        # From Core 3.39.0 delete_arrays refuses a read-only simulation and
        # then calls _delete_arrays, which holds the deletion itself.
        # From Core 3.49.28 Holder tracks formula-supplied conversion inputs.
        holder_methods = holder_methods + tuple(
            name
            for name in (
                "_delete_arrays",
                "_conversion_input_wins",
                "_purge_invalidated",
                # Later Core releases split set_input and _set into these.
                "_enter_input_context",
                "_invalidate_before_input",
                "_run_custom_input_handler",
                "_input_kind_and_branch",
                "_input_storage_period",
                "_record_stored_input_tier",
            )
            if hasattr(core_holder.Holder, name)
        )
        for name, method in execute_core_members(
            core_holder.Holder, holder_methods, namespace
        ).items():
            setattr(Holder, name, method)
        helper_source = Path(core_helpers_module.__file__)
        # Later compatible Core releases add helper calls to these routes.
        # Execute the installed helper bodies together so their internal
        # dependencies remain the real implementation across Core versions.
        helper_names = tuple(
            node.name
            for node in source_tree(helper_source).body
            if isinstance(node, ast.FunctionDef)
        )
        helpers = types.ModuleType("policyengine_core.holders.helpers")
        helpers.__dict__.update(namespace)
        helpers.__dict__["__name__"] = helpers.__name__
        helpers.__dict__["__package__"] = "policyengine_core.holders"
        exec(compiled_definitions(helper_source), helpers.__dict__)
        core_helpers = {name: helpers.__dict__[name] for name in helper_names}
        namespace.update(core_helpers)
        # Variable supplies this default handler for yearly FLOW variables.
        for variable in system.variables.values():
            variable.set_input = core_helpers["set_input_divide_by_period"]
        # Core 3.33.12 cleans overlapping raw seeds after a direct set_input;
        # 3.33.2 does this only in dispatch/divide helpers. Keep the reference
        # model tied to the selected behavior rather than a version string.
        self.cleans_raw_overlaps = "_drop_calculated_over_own_period" in core_helpers
        # _latest_input_key calls _end_order, which uses Core's calendar
        # table even for yearly sources. Load that literal from the module
        # that defines _end_order rather than maintaining a second calendar
        # table.
        day_offsets = next(
            node.value
            for node in source_tree(function_sources["_end_order"]).body
            if isinstance(node, ast.Assign)
            and any(
                isinstance(target, ast.Name) and target.id == "_DAYS_BEFORE_MONTH"
                for target in node.targets
            )
        )
        namespace["_DAYS_BEFORE_MONTH"] = ast.literal_eval(day_offsets)
        for function_source in dict.fromkeys(function_sources.values()):
            execute(
                function_source,
                tuple(
                    name
                    for name, defined_in in function_sources.items()
                    if defined_in == function_source
                ),
                namespace,
            )
        sim_methods = (
            "set_input",
            "delete_arrays",
            "_get_store_history",
            "_get_requested_variables",
            "_drop_values_that_may_depend_on",
            "build_from_dataset",
            "clone",
            "get_branch",
            "apply_reform",
            # From Core 3.34.8 apply_reform rebinds holders to the reformed
            # system, and each existing branch to its own, before replaying
            # inputs.
            "_bind_to_tax_benefit_system",
            "_invalidate_all_caches",
            "drop_computed_arrays",
            "extract_person",
            "_get_visible_branch_names",
            "_get_set_input_periods",
            "_get_recorded_input_array",
            "_calculate",
            "calculate_add",
            "calculate_divide",
            "_cache_option_result",
            "_calculation_start",
            "_cache_result",
            "_may_keep",
            "_input_set_meanwhile",
            "_drop_computed",
        )
        sim_methods = sim_methods + tuple(
            name
            for name in (
                "_set_fallback_cache_status",
                "_fallback_is_uncached",
                "_uncached_fallback",
                # From Core 3.41.0 clone and get_branch call it.
                "_current_law_source",
                # Later Core releases split clone, get_branch,
                # extract_person, _invalidate_all_caches and
                # _bind_to_tax_benefit_system into these.
                "_copy_attributes_to",
                "_set_clone_storage_folder",
                "_give_clone_current_law",
                "_registered_branch",
                "_new_branch",
                "_share_tracers_and_counts",
                "_first_known_inputs",
                "_preserved_user_inputs",
                "_clear_holder_storages",
                "_replay_preserved_user_inputs",
                "_bind_populations_to_system",
            )
            if hasattr(core_simulation.Simulation, name)
        )
        for name, method in execute_core_members(
            core_simulation.Simulation, sim_methods, namespace
        ).items():
            setattr(Simulation, name, method)
        builder_methods = (
            "build_default_simulation",
            "build_from_variables",
            "build_from_dict",
            "build_from_entities",
            "finalize_variables_init",
        )
        # Later Core releases move build_from_entities' check of the entity
        # names into this method.
        builder_methods = builder_methods + tuple(
            name
            for name in ("_refuse_unknown_entities",)
            if hasattr(core_builder.SimulationBuilder, name)
        )
        for name, method in execute_core_members(
            core_builder.SimulationBuilder, builder_methods, namespace
        ).items():
            setattr(Builder, name, method)
        # Later Core releases add methods that the copied ones call, such as a
        # builder's step that gives a simulation its populations. Copy each
        # one the stand-ins lack.
        self.copied_because_used = copy_members_the_copies_use(
            {
                core_holder.Holder: Holder,
                core_simulation.Simulation: Simulation,
                core_builder.SimulationBuilder: Builder,
                core_population.Population: Population,
            },
            {
                core_holder.Holder: holder_methods,
                core_simulation.Simulation: sim_methods,
                core_builder.SimulationBuilder: builder_methods,
            },
            namespace,
        )

        def module(name, **values):
            result = types.ModuleType(name)
            result.__dict__.update(values)
            return result

        dumper = module(
            "policyengine_core.tools.simulation_dumper",
            os=os,
            warnings=warnings,
            Simulation=Simulation,
            OnDiskStorage=Disk,
            ETERNITY="eternity",
            next_sequence_number=next_sequence_number,
            DERIVED_PERIODS_FILE="derived_periods.txt",
            DUMP_FORMAT_FILE="dump_format.txt",
            DUMP_FORMAT_VERSION=1,
            _dump_entity=lambda *args: None,
            _restore_entity=lambda *args: 1,
            # From Core 3.33.13 restore_simulation also restores each
            # population's count; the fixture's one-person populations keep
            # theirs.
            _restore_count=lambda *args: None,
        )
        execute(
            Path(core_dumper_module.__file__),
            (
                "dump_simulation",
                "restore_simulation",
                "_dump_holder",
                "_restore_holder",
                "_restore_input",
            ),
            dumper.__dict__,
        )
        period_hooks = module(
            "policyengine_us.tools.social_security_periods",
            np=np,
            YEAR="year",
            CoreSimulation=Simulation,
            SOCIAL_SECURITY_COMPONENTS=COMPONENTS,
            wraps=wraps,
        )
        enums = execute(
            ROOT / "tools/social_security_benefit_levers.py",
            ("SocialSecurityBenefitSource", "SocialSecurityFund"),
            {"Enum": Enum, "__name__": __name__},
        )
        period_hooks.__dict__.update(enums)
        execute(
            ROOT / "tools/social_security_periods.py",
            (
                "install_social_security_period_compatibility",
                "_calculate_social_security_period",
            ),
            period_hooks.__dict__,
        )
        modules = {
            "policyengine_core": module("policyengine_core"),
            "policyengine_core.holders": module(
                "policyengine_core.holders", Holder=Holder
            ),
            "policyengine_core.holders.helpers": helpers,
            "policyengine_core.simulations": module(
                "policyengine_core.simulations", Simulation=Simulation
            ),
            "policyengine_core.simulations.simulation": module(
                "policyengine_core.simulations.simulation",
                _note_input_change=core_value("_note_input_change"),
                _calculation_frames=calculation_frames,
                _taint_waiting_frames=namespace["_taint_waiting_frames"],
                NpEncoder=core_value("NpEncoder"),
            ),
            "policyengine_core.simulations.simulation_builder": module(
                "policyengine_core.simulations.simulation_builder",
                SimulationBuilder=Builder,
            ),
            "policyengine_core.tools": module(
                "policyengine_core.tools", simulation_dumper=dumper
            ),
            "policyengine_core.tools.simulation_dumper": dumper,
            "policyengine_us": module("policyengine_us", Simulation=Simulation),
            "policyengine_us.tools": module("policyengine_us.tools"),
            "policyengine_us.tools.social_security_periods": period_hooks,
        }
        self.stack.enter_context(patch.dict(sys.modules, modules))
        # Mutation evidence may supply a separate, minimally reverted source
        # copy; normal tests always execute the actual production module.
        hook_source = Path(
            os.environ.get(
                "SOCIAL_SECURITY_INPUT_SOURCE", ROOT / "tools/social_security_inputs.py"
            )
        )
        # The hook module imports the data-year projection's switch reader;
        # run that module's unmodified source too, so the country stays
        # unimported. This tree has no switch, which reads as off. The
        # gate's own imports are supplied here, since only its definitions
        # run. Its reader of a system's tree comes from policyengine_us.spm,
        # which imports the country; for a system without spm's
        # copy-on-write barrier, as here, that reader gives ``parameters``.
        gate = {
            "ParameterNotFoundError": ParameterNotFoundError,
            "to_period": as_period,
            "cache": cache,
        }
        exec(compiled_definitions(ROOT / "tools/social_security/stage1_gate.py"), gate)
        gate["_tree_reader"] = lambda: own_parameters
        hook_module = module(
            "_social_security_state_hooks",
            json=json,
            ContextVar=ContextVar,
            WeakKeyDictionary=WeakKeyDictionary,
            advance_sequence_past=advance_sequence_past,
            ref=ref,
            dataclass=dataclass,
            wraps=wraps,
            Path=Path,
            next_sequence_number=next_sequence_number,
            get_stored_input=namespace["get_stored_input"],
            to_period=as_period,
            NpEncoder=core_value("NpEncoder"),
            MONTH=periods.MONTH,
            _untraced=core_value("_untraced"),
            WATCHED=gate["WATCHED"],
            projection_on=gate["projection_on"],
            switch_ever_on=gate["switch_ever_on"],
            read_tree=gate["read_tree"],
        )
        self.stack.enter_context(
            patch.dict(sys.modules, {hook_module.__name__: hook_module})
        )
        hook_namespace = hook_module.__dict__
        # Keep every assignment, class and function from the real hook module;
        # execute anew for each example so all mutable state stays private.
        exec(compiled_definitions(hook_source), hook_namespace)
        hook_namespace["install_social_security_input_compatibility"]()
        self.Simulation = Simulation
        self.DelegatingSimulation = DelegatingSimulation
        self.Builder = Builder
        self.Dataset = Dataset
        self.system = system
        self.hooks = hook_namespace
        self.dumper = dumper
        self.helpers = helpers
        self.next_sequence_number = next_sequence_number

    def close(self):
        self.stack.close()
