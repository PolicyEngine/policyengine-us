"""Explicit, serializable selection of the canonical SPM forecast.

The calculator owns measurement formulas. The country owns model construction,
input handling and policy resources. Geography is never inferred from a missing
county: callers must explicitly select national or a particular metropolitan area.
"""

import re
from collections.abc import Mapping
from contextlib import contextmanager
from copy import copy, deepcopy
from functools import lru_cache
from inspect import ismethod, signature

from policyengine_core import periods as periods_
from policyengine_core.parameters import Parameter, ParameterScale
from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_core.taxbenefitsystems import TaxBenefitSystem
from spm_calculator.errors import SPMInputError
from spm_calculator.policyengine_adapter import (
    FORMULA_OWNED_INPUTS,
    PolicyEngineSPMProvider,
)
from spm_calculator.rolling_forecast import load_forecast


CONFIG_FIELDS = frozenset(
    {
        "forecast_content_sha256",
        "scenario",
        "geography_kind",
        "geography_id",
        "county_vintage",
        "as_of",
    }
)

# Poverty outputs this country derives from the calculator's measurement.
#
# ``FORMULA_OWNED_INPUTS`` names what the calculator owns: the thresholds, the
# SPM resource total, and the canonical indicators ``poverty_line``,
# ``poverty_gap``, ``spm_unit_is_in_spm_poverty`` and
# ``spm_unit_is_in_deep_spm_poverty``. These names are country-side functions
# of those same values - ``in_poverty`` of ``poverty_gap``,
# ``deep_poverty_line`` of ``poverty_line``, ``deep_poverty_gap`` of
# ``deep_poverty_line`` and ``spm_unit_net_income``, ``in_deep_poverty`` of
# ``deep_poverty_gap``, and ``person_in_poverty`` of ``in_poverty`` - so a
# dataset column for any of them is an alias for a formula-owned output under a
# name the calculator does not police. Accepting one lets the poverty
# calculation documented in ``docs/usage/microsimulation.md`` and the canonical
# indicator publish different poverty rates for the same population: a dataset
# storing ``in_poverty=[False, False]`` alongside a population every unit of
# which is below its threshold reports 0% and 100% at once.
DERIVED_POVERTY_OUTPUTS = frozenset(
    {
        "deep_poverty_gap",
        "deep_poverty_line",
        "in_deep_poverty",
        "in_poverty",
        "person_in_poverty",
    }
)

# The household-to-SPM-unit housing allocation is computed here, from the
# modelled award and the awarded family's tenant contribution. A dataset that
# stored either quantity would override an allocation the country derives.
SPM_ALLOCATION_OUTPUTS = frozenset(
    {
        "spm_unit_allocated_housing_subsidy",
        "spm_unit_allocated_tenant_payment",
    }
)

# Every name a dataset must not store, from either side of the boundary.
REJECTED_DATASET_INPUTS = (
    frozenset(FORMULA_OWNED_INPUTS) | DERIVED_POVERTY_OUTPUTS | SPM_ALLOCATION_OUTPUTS
)

# This source role has a head/spouse fallback for household situations. A
# population producer must retain its observed boolean instead of treating the
# fallback formula as ownership of the input. This declaration permits source
# delivery; it does not permit synthesizing a default value when data are absent.
DATASET_SOURCE_INPUTS = frozenset({"is_spm_independent_minor_role"})

COUNTY_FIPS_PATTERN = re.compile(r"[0-9]{5}")

# Where a simulation keeps its behavioural-response measurements, by period
# (``variables/gov/simulation/behavioral_response_measurements.py``). They are
# cached formula output kept outside the holders, so the simulation's clone,
# branch and invalidation paths below handle them explicitly.
BEHAVIORAL_RESPONSE_CACHE_ATTR = "_behavioral_response_measurements"

COUNTY_INPUT_FIX = (
    'send county_fips as a five-digit string (for example "06037"), or select '
    'geography_kind="national" in the spm configuration'
)


def is_county_fips(value):
    """Accept only a five-digit county FIPS code, supplied as text.

    The advertised contract is a five-digit *string*. Stringifying whatever
    arrived enforced the digit count alone, so an integer whose decimal form
    happens to be five digits (``36061``) passed, while the same mistake for a
    state whose code carries a leading zero (``6037``, meaning Los Angeles
    County ``06037``) failed - one silently accepted, the other reported as an
    absent county. Reject every non-text value here instead, so an integer
    county code, a pandas missing value and a truncated code all fail the same
    way and name the same fix.

    ``numpy.str_`` and ``numpy.bytes_`` subclass ``str`` and ``bytes``, so a
    county read back out of the model - which stores ``county_fips`` as text -
    is still accepted. A within-state CPS code such as ``5`` and a missing
    value such as ``nan`` fail as an absent county rather than an unrecognised
    one, whichever type they arrive as.
    """
    if isinstance(value, bytes):
        value = value.decode()
    if not isinstance(value, str):
        return False
    return COUNTY_FIPS_PATTERN.fullmatch(value) is not None


class CountyRequiringSPMProvider(PolicyEngineSPMProvider):
    """Name the caller's fix when a county selection has no usable county.

    The calculator reports an absent county only for ``None`` and the empty
    string, and reports anything else as an unavailable county. A legacy
    population file storing the CPS within-state integer code, or a household
    request sending an integer or a missing value, would otherwise be told its
    county assignment is unavailable, which points at the artifact instead of
    at the input.

    This provider also remembers which counties the model was handed as
    something other than text. ``county_fips`` declares ``value_type = str``,
    but core maps ``str`` to the numpy ``object`` dtype, so the model stores
    whatever it is given and an integer column stays integers - and both
    readers of that column stringify before calling a provider. An integer
    county code for a state without a leading zero therefore arrived here
    indistinguishable from the same code sent correctly as a string, and was
    silently accepted, while the same mistake for California (``6037`` for Los
    Angeles County ``06037``) was reported as an absent county. Recording the
    input's type at the one point that still sees it, and rejecting it when a
    county measurement actually needs that county, makes the two fail the same
    way without demanding SPM geography from a caller who never asks for it.
    """

    def __post_init__(self):
        super().__post_init__()
        # The base is a frozen dataclass, so this receipt of input types is
        # attached rather than declared. It maps (year, county text) to the
        # repr of what was actually supplied, and ``record_county_input_types``
        # replaces a year's entries outright, so correcting an input clears it.
        object.__setattr__(self, "_untyped_counties", {})

    def snapshot(self, *, copy_receipts=False):
        snapshot = super().snapshot(copy_receipts=copy_receipts)
        if copy_receipts:
            # A new simulation re-reads its own inputs; only a clone, which
            # keeps this simulation's holders, inherits what they held.
            snapshot._untyped_counties.update(self._untyped_counties)
        return snapshot

    def record_county_input_types(self, year, values):
        """Replace this year's record of counties not supplied as text.

        Replacing rather than accumulating is what lets a caller correct the
        input: re-setting ``county_fips`` for a period re-derives the record
        for that period from what the model now holds.
        """
        if self.geography_kind != "county":
            # Nothing will ask this provider for a county.
            return
        untyped = self._untyped_counties
        for key in [key for key in untyped if key[0] == year]:
            del untyped[key]
        for value in values:
            if not isinstance(value, (str, bytes)):
                text = str(value)
                untyped[(year, text)] = repr(value)
                if not isinstance(value, bool):
                    try:
                        fval = float(value)
                    except (TypeError, ValueError):
                        fval = None
                    if fval is not None and fval == fval and fval.is_integer():
                        text = str(int(fval))
                if len(text) == 5 and text.isascii() and text.isdigit():
                    untyped[(year, text)] = repr(value)
                elif (
                    len(text) == 4
                    and text.isascii()
                    and text.isdigit()
                    and text[0] != "0"
                ):
                    untyped[(year, f"0{text}")] = repr(value)

    def require_county_input(self, year, county_fips):
        """Reject a county this provider cannot honour as a five-digit string."""
        if self.geography_kind != "county":
            return
        if is_county_fips(county_fips):
            supplied = self._untyped_counties.get((year, county_fips))
            if supplied is None:
                return
            # The county reaching a provider has already been stringified by
            # the variable that read the column, so this is as precise as the
            # rejection gets: every request for this county in this year
            # fails, not only the household whose input was mistyped.
            raise SPMInputError(
                "SPM_GEOGRAPHY_REQUIRED",
                f"County {county_fips} was supplied for {year} as {supplied}, "
                f"not as text: {COUNTY_INPUT_FIX}",
            )
        raise SPMInputError(
            "SPM_GEOGRAPHY_REQUIRED",
            f"County selection has no county FIPS input ({county_fips!r}): "
            f"{COUNTY_INPUT_FIX}",
        )

    def _amounts(self, year, adults, children, tenure, county):
        # Check before the memo, so a cache entry filled by a correctly typed
        # row cannot let an identically spelled untyped row through.
        self.require_county_input(year, county)
        return super()._amounts(year, adults, children, tenure, county)

    def calculate_unit(self, *, year, adults, children, tenure, county_fips=None):
        self.require_county_input(year, county_fips)
        return super().calculate_unit(
            year=year,
            adults=adults,
            children=children,
            tenure=tenure,
            county_fips=county_fips,
        )


def masked_policyengine_amount(unit, period, field, mask):
    """Return canonical float64 amounts for the units selected by ``mask``.

    The calculator's ``policyengine_amount`` evaluates every unit in the
    population, so a resource formula that only needs the SPM housing portion
    for units with housing assistance to cap would otherwise demand SPM
    geography and composition from units that never use them. Evaluate the
    selected units only, through the same provider path, so the county and
    composition requirements, the typed errors and the receipts attach to
    exactly the units whose result depends on the measurement. Unselected
    units return 0.0 and record nothing.
    """
    import numpy as np

    fields = (
        "reference_threshold",
        "unadjusted_threshold",
        "geographic_factor",
        "threshold",
        "housing_portion",
    )
    if field not in fields:
        raise ValueError(f"Unknown SPM amount field: {field}")
    index = fields.index(field)
    mask = np.asarray(mask, dtype=bool)
    result = np.zeros(mask.shape, dtype=np.float64)
    if not mask.any():
        return result
    bound = unit.simulation.tax_benefit_system.spm_forecast_provider
    adults = np.asarray(unit("spm_measurement_adults", period))[mask]
    children = np.asarray(unit("spm_measurement_children", period))[mask]
    if np.any(adults < 1):
        raise SPMInputError(
            "SPM_COMPOSITION_REQUIRED",
            "SPM unit has no classified adult: supply source-backed independence or household head/spouse structure",
        )
    tenures = np.asarray(unit("spm_unit_tenure_type", period).decode_to_str())[mask]
    if bound.geography_kind == "county":
        counties = np.asarray(unit.household("county_fips", period))[mask]
    else:
        counties = [None] * len(adults)
    rows = [
        bound._amounts(
            int(period.start.year),
            int(a),
            int(k),
            str(t).lower(),
            None if c is None else (c.decode() if isinstance(c, bytes) else str(c)),
        )
        for a, k, t, c in zip(adults, children, tenures, counties)
    ]
    result[mask] = [row[index] for row in rows]
    return result


@lru_cache(maxsize=1)
def _installed_forecast():
    """Verify the bundled immutable artifact once; never download data."""
    return load_forecast()


def create_spm_provider(config=None):
    """Resolve a public configuration against this installed calculator."""
    if config is None:
        config = {}
    if not isinstance(config, Mapping):
        raise TypeError("spm must be a mapping of explicit forecast settings")
    unknown = set(config) - CONFIG_FIELDS
    if unknown:
        raise ValueError(f"Unknown spm settings: {', '.join(sorted(unknown))}")
    forecast = _installed_forecast()
    expected = config.get("forecast_content_sha256")
    if expected is not None and expected != forecast.content_sha256:
        raise ValueError(
            "The installed SPM forecast does not match forecast_content_sha256"
        )
    return CountyRequiringSPMProvider(
        forecast=forecast,
        **{
            key: value
            for key, value in config.items()
            if key != "forecast_content_sha256"
        },
    )


def spm_config(provider):
    """Return detached JSON-compatible settings suitable for a bundle receipt."""
    return {
        "forecast_content_sha256": provider.forecast.content_sha256,
        "scenario": provider.scenario,
        "geography_kind": provider.geography_kind,
        "geography_id": provider.geography_id,
        "county_vintage": provider.county_vintage,
        "as_of": provider.as_of,
    }


SHARED_TREE_MARK = "_spm_tree_is_shared"


def mark_tree_shared(tree):
    """Record that more than one system can now read this parameter tree.

    Ownership is tracked on the tree rather than on the systems reading it,
    because a system's own history says nothing about who else holds the tree
    it is pointing at: a system that took a private copy, and then lent it to a
    second simulation, must stop writing to that copy in place. The mark is
    one-way. Dropping it would need to know when the last other reader went
    away, and a tree wrongly believed private is silently shared state, while a
    tree wrongly believed shared only costs one clone.
    """
    if tree is not None:
        setattr(tree, SHARED_TREE_MARK, True)
    return tree


def unmark_tree_shared(tree):
    """Record that this tree has exactly one reader.

    Core's ``ParameterNode.clone`` copies the node's instance dictionary, so a
    clone taken from a shared tree arrives carrying the mark even though it is
    brand new and private.
    """
    if tree is not None:
        setattr(tree, SHARED_TREE_MARK, False)
    return tree


def tree_is_shared(tree):
    return tree is not None and getattr(tree, SHARED_TREE_MARK, False)


SHARED_POLICY_BASES = {}


def shared_policy_class(base):
    """Return the shared-parameter subclass of ``base``, creating it once.

    ``share_spm_policy`` hands back a system whose parameter tree belongs to
    someone else, so the tree needs a read barrier that a plain attribute
    cannot provide. Subclassing keeps that barrier off every other system: an
    independently built ``CountryTaxBenefitSystem`` is untouched.
    """
    if getattr(base, "shared_policy_base", None) is not None:
        # Already a shared-policy class: sharing a shared system is idempotent.
        return base
    created = SHARED_POLICY_BASES.get(base)
    if created is None:
        name = f"SharedParameter{base.__name__}"
        if name in globals():
            # Two bases sharing a class name would otherwise publish one class
            # under the other's name, and pickle would restore the wrong one.
            name = f"{name}{len(SHARED_POLICY_BASES) + 1}"
        created = type(
            name, (SharedParameterPolicy, base), {"shared_policy_base": base}
        )
        # Publish it under its own name so a system built from it still pickles:
        # a class only reachable from a dictionary has no import path.
        created.__module__ = __name__
        created.__qualname__ = name
        globals()[name] = created
        SHARED_POLICY_BASES[base] = created
    return created


class SharedParameterPolicy:
    """Policy state that borrows another system's parameter tree.

    Reading parameters through this system costs nothing: the tree and its warm
    at-instant caches are the lending system's own. Writing to it must not
    happen at all, because core applies a reform to whatever tree the system
    hands it - ``Simulation.apply_reform`` calls ``reform.apply(system)``
    directly, bypassing ``Reform.__init__``'s defensive clone - and a mutated
    shared tree changes unrelated simulations, including ones already built.

    So the tree is copy-on-write. Reform application arms the read barrier;
    the first read of ``parameters`` inside that window takes a private clone
    through core, leaving the lending system's tree and warm caches untouched.
    Cloning rebuilds every node of a 130,000-parameter tree and takes seconds,
    which is why it is deferred to the reforms that actually reach the tree:
    the structural reform that every simulation re-applies at its own start
    instant only rebinds variables, so it never reads ``parameters`` and never
    pays for a clone.
    """

    shared_policy_base = None

    @property
    def parameters(self):
        if self.__dict__.get("detaching_shared_parameters", False):
            self.detach_parameters()
        return self.__dict__["shared_parameters"]

    @parameters.setter
    def parameters(self, value):
        self.__dict__["shared_parameters"] = value

    @property
    def shares_parameters(self):
        """Whether anything but this system can see writes to this tree."""
        return tree_is_shared(self.__dict__["shared_parameters"])

    @property
    def detaching_shared_parameters(self):
        """Whether a reform is being applied to this system right now."""
        return self.__dict__.get("detaching_shared_parameters", False)

    def detach_parameters(self):
        """Take a private copy of the shared tree; report whether one was made."""
        tree = self.__dict__["shared_parameters"]
        if tree is None or not tree_is_shared(tree):
            return False
        # Clear the barrier first: cloning reads the tree through core, and
        # that read must not re-enter this method.
        self.__dict__["detaching_shared_parameters"] = False
        self.__dict__["shared_parameters"] = unmark_tree_shared(tree.clone())
        # The lender keeps its warm at-instant cache; this system starts cold
        # because its parameter values are about to differ.
        self._parameters_at_instant_cache = {}
        return True

    @contextmanager
    def detaching_parameters(self):
        """Arm the copy-on-write barrier for the duration of a reform."""
        previous = self.__dict__.get("detaching_shared_parameters", False)
        self.__dict__["detaching_shared_parameters"] = True
        try:
            yield
        finally:
            self.__dict__["detaching_shared_parameters"] = previous

    def apply_reform_set(self, reform):
        # Core applies a reform to this system's own tree, so detach first
        # however the reform arrives.
        with self.detaching_parameters():
            return super().apply_reform_set(reform)

    def modify_parameters(self, modifier_function):
        # The documented way for a reform to edit parameters, and core hands
        # the live tree to the modifier rather than a copy.
        self.detach_parameters()
        return super().modify_parameters(modifier_function)

    def load_extension(self, extension):
        # Core merges the extension's parameters into this tree in place.
        self.detach_parameters()
        return super().load_extension(extension)

    def add_abolition_parameters(self):
        # Core adds an abolition child per variable, in place.
        self.detach_parameters()
        return super().add_abolition_parameters()

    def clone(self):
        # Core's clone writes the cloned tree into the new instance's
        # dictionary, where this class's property shadows it, so hand it an
        # ordinary instance and let the base decide how to clone.
        return type(self).shared_policy_base.clone(self.unshared_copy())

    def unshared_copy(self):
        """A plain shallow copy holding the tree as an ordinary attribute.

        Core's ``TaxBenefitSystem.clone`` writes the cloned tree straight into
        the new instance's ``__dict__`` under ``parameters``, which this class's
        property would shadow, so anything that clones through core starts from
        an ordinary instance instead.
        """
        policy = copy(self)
        tree = policy.__dict__.pop("shared_parameters", None)
        policy.__dict__.pop("shares_parameters_with_lender", None)
        policy.__dict__.pop("detaching_shared_parameters", None)
        policy.__class__ = type(self).shared_policy_base
        policy.parameters = tree
        return policy


def plain_policy_copy(system):
    """Shallow-copy any system into one that holds its tree as an attribute."""
    if isinstance(system, SharedParameterPolicy):
        return system.unshared_copy()
    return copy(system)


def with_parameter_barrier(system):
    """Give ``system`` a copy-on-write parameter tree, in place.

    Every simulation's own system carries the barrier, not only the ones that
    borrow the shipped policy, because the tree a simulation starts out owning
    can acquire other readers later - a branch copies the system, and another
    simulation can be built on it - and from then on a reform must clone
    before it writes. Whether anyone else is reading is recorded on the tree
    (see :func:`mark_tree_shared`), so installing the barrier costs nothing
    and changes nothing on its own.
    """
    if isinstance(system, SharedParameterPolicy):
        return system
    system.__class__ = shared_policy_class(type(system))
    system.__dict__["shared_parameters"] = system.__dict__.pop("parameters", None)
    system.__dict__["detaching_shared_parameters"] = False
    return system


def bind_private_entities(policy):
    """Give ``policy`` its own Entity objects, bound to its own registry.

    An Entity resolves variable names through the system it is bound to
    (``Entity.get_variable``), and a population asks its entity before reading
    or creating a holder. Sharing the lending system's entities therefore sent
    every holder lookup to the lending system's registry, so a variable that a
    reform added to this system's private registry was invisible to
    ``set_input``, which raised ``VariableNotFoundError`` for a variable the
    system plainly had.

    Core's own constructor and ``clone`` copy entities for the same reason.
    Unlike ``clone``, keep ``person_entity`` and ``group_entities`` pointing at
    the very objects in ``entities``, so there is exactly one entity object per
    key to rebind.
    """
    entities = [copy(entity) for entity in policy.entities]
    by_key = {entity.key: entity for entity in entities}
    policy.entities = entities
    policy.person_entity = by_key[policy.person_entity.key]
    policy.group_entities = [by_key[entity.key] for entity in policy.group_entities]
    policy.group_entity_keys = [entity.key for entity in policy.group_entities]
    for entity in entities:
        entity.set_tax_benefit_system(policy)
    return policy


def isolate_parameter_tracing(system, tracer, branch_name):
    """Give ``system`` its own root parameter node, primed for ``tracer``.

    Core marks a traced request by writing that request's tracer, trace flag
    and branch name onto the root node of the parameter tree, and the root then
    caches the resulting ``TracingParameterNodeAtInstant`` in its own
    at-instant cache. On a shared tree the second request reuses the first
    request's cached tracing node, so its parameter accesses are recorded
    against the first request's tracer - or, once that request's trace frame
    has closed, recorded nowhere at all - and the shared tree is left holding a
    finished request's tracer for every simulation that reads it afterwards.

    Only the root carries those fields: children are wrapped on the fly from
    the root's tracing node and cache plain at-instant nodes. A shallow copy of
    the root - the same children, its own at-instant cache and its own trace
    fields - therefore isolates a request's parameter receipts completely, and
    costs microseconds rather than the seconds a full tree clone takes. The
    children stay shared, so a later reform still detaches the whole tree.

    Prime the copy as traced rather than waiting for core to mark it. Core sets
    those fields in ``_run_formula``, but ``_calculate`` reads
    ``parameters(period).gov.abolitions`` first, so the at-instant node for
    each period is built and cached before the tree is ever marked as traced
    and no parameter access is recorded at all.
    """
    root = system.parameters
    if root is None:
        return None
    if tree_is_shared(root):
        private = copy(root)
        private._at_instant_cache = {}
        # The copy shares the original's children, and each child's parent
        # still points at the original root, so an edit made through a child
        # would clear the original's at-instant cache and leave this one
        # stale. Mark the copy shared: any write detaches a real clone first.
        mark_tree_shared(private)
        system.parameters = private
        system._parameters_at_instant_cache = {}
        root = private
    else:
        # Nobody else reads this tree, so it can be marked traced where it
        # stands - and leaving it in place keeps each parameter's parent
        # pointing at the root whose at-instant cache an edit has to clear.
        root._at_instant_cache = {}
        system._parameters_at_instant_cache = {}
    root.trace = True
    root.tracer = tracer
    root.branch_name = branch_name
    return root


def share_spm_policy(system):
    """Isolate receipts and variable registration without rebuilding policy.

    An ordinary simulation applies no user reform, so it needs private
    receipts, a private variable registry and private entities to resolve that
    registry - not a private copy of the policy itself. It is also new rather
    than cloned, so no previous receipt belongs to it.

    Core's ``TaxBenefitSystem.clone()`` rebuilds the whole parameter tree node
    by node and empties both at-instant caches, and this country then
    deep-copies every variable object on top; doing that per household
    simulation throws away the shared instance's warm parameter caches and
    lands on household API request latency.

    So share the parameter tree and its at-instant caches, and reuse the
    variable objects. Every core operation that a reform performs on a variable
    (add_variable, replace_variable, update_variable, neutralize_variable,
    annualize_variable) rebinds ``variables[name]`` to a newly constructed
    object rather than mutating the registered one, so a private dict is enough
    to keep this simulation's registration - including the structural reform
    re-applied at its own start instant - out of the shared instance.
    ``test_ordinary_simulation_shares_default_policy_state`` enforces that
    invariant against the shared instance itself.

    A reform that reaches the parameter tree has no such protection, so the
    returned system takes a private copy of the tree the first time a reform
    reads it: see :class:`SharedParameterPolicy`.
    """
    policy = copy(system)
    policy.variables = dict(system.variables)
    bind_private_entities(policy)
    with_parameter_barrier(policy)
    # The lender is now one reader among several, so neither side may write to
    # this tree in place - including a lender that had taken a private copy.
    mark_tree_shared(policy.__dict__["shared_parameters"])
    policy.spm_forecast_provider = system.spm_forecast_provider.snapshot(
        copy_receipts=False
    )
    return policy


class LentParameters:
    """Stands in for a tree that core's system clone should not rebuild."""

    def __init__(self, tree):
        self.tree = tree

    def clone(self):
        return self.tree


def clone_spm_system(system, *, copy_receipts=True, parameters=None):
    """Clone policy state without reconstructing partially defined reforms.

    Core's Variable.clone() calls the variable class with no baseline metadata,
    losing instance changes such as neutralization and inherited reform fields.
    Let core clone parameters/entities, then copy the actual variable state.

    Pass ``parameters`` to give the clone that tree instead of a clone of
    ``system``'s own.
    """
    policy = plain_policy_copy(system)
    policy.variables = {}
    if parameters is not None:
        policy.parameters = LentParameters(parameters)
    cloned = TaxBenefitSystem.clone(policy)
    if parameters is None:
        unmark_tree_shared(cloned.parameters)
    # Core copies ``entities``, ``person_entity`` and ``group_entities``
    # separately, leaving two objects per group entity key; keep one, so a
    # rebind reaches every reader of that entity.
    by_key = {entity.key: entity for entity in cloned.entities}
    cloned.person_entity = by_key[cloned.person_entity.key]
    cloned.group_entities = [by_key[entity.key] for entity in cloned.group_entities]
    cloned.group_entity_keys = [entity.key for entity in cloned.group_entities]
    for entity in cloned.entities:
        entity.set_tax_benefit_system(cloned)
    memo = {id(system): cloned, id(system.parameters): cloned.parameters}
    for entity in system.entities:
        memo[id(entity)] = by_key[entity.key]
    for variable in system.variables.values():
        memo[id(variable.entity)] = by_key[variable.entity.key]
    cloned.variables = deepcopy(system.variables, memo)
    cloned.spm_forecast_provider = system.spm_forecast_provider.snapshot(
        copy_receipts=copy_receipts
    )
    # The record a default system keeps to derive reform systems holds its
    # own variable objects, which the clone has replaced: keeping it would
    # keep those objects alive for as long as the clone.
    cloned.__dict__.pop("_unreformed_build", None)
    # A clone owns its tree outright, but it does not keep it to itself: a
    # branch copies the system, and another simulation can be built on it, at
    # which point a reform must clone before it writes. ``plain_policy_copy``
    # strips the barrier so core can clone through an ordinary instance, so
    # put it back - without it, a branch of a clone rewrites the clone's own
    # policy, which is the defect this class exists to prevent.
    with_parameter_barrier(cloned)
    return cloned


def copy_metadata(value):
    """Copy the dictionaries in ``value``, the only part of it core writes to.

    Its lists, and whatever they hold, stay shared. They are three quarters of
    its memory.
    """
    if isinstance(value, dict):
        return {key: copy_metadata(item) for key, item in value.items()}
    return value


def copy_parameter_nodes(node, parent=None):
    """Copy a parameter tree, sharing only its dated entries and metadata lists.

    Everything else matches a clone: each node, history, at-instant cache and
    metadata dictionary outside those lists is the copy's own, so the copy builds
    every view from its histories, and an update, interpolation or added child on
    either tree leaves the other's numbers alone. Only a reform modifier assigns
    an entry's value after core builds the entry, and it runs on a private tree
    (see :class:`SharedParameterPolicy`). The 1.3 million entries are what a
    clone spends most of its time rebuilding.
    """
    copied = object.__new__(type(node))
    copied.__dict__.update(node.__dict__)
    copied.metadata = copy_metadata(node.metadata)
    if isinstance(node, Parameter):
        copied.values_list = list(node.values_list)
    elif isinstance(node, ParameterScale):
        copied.brackets = [
            copy_parameter_nodes(bracket, copied) for bracket in node.brackets
        ]
    else:
        copied.children = {
            name: copy_parameter_nodes(child, copied)
            for name, child in node.children.items()
        }
        for name, child in copied.children.items():
            setattr(copied, name, child)
        copied._at_instant_cache = {}
    # After the children, as in a clone, because each child sets an attribute of
    # its own name: Medicaid's categories have a child named ``parent``.
    copied.parent = parent
    return copied


def pin_spm_policy(system):
    """Clone ``system`` for a pin to edit, rebuilding no dated values if it can.

    A pin edits a few hundred of the tree's 143,000 nodes through
    ``Parameter.update``, which never touches an entry it replaces. So the result
    differs from a clone only in sharing what :func:`copy_parameter_nodes`
    shares, which makes both trees count as shared: a reform of either system
    takes a full clone before it writes. A system with no barrier cannot do that,
    and marking a tree while a reform writes to it would detach the system from
    that tree, so both of those get an ordinary clone. Assigning an entry's value
    still reaches the other tree outside a reform method, as it reaches every
    reader of any shared tree, and in a reform that builds this pin once its
    barrier has fired.
    """
    if (
        not isinstance(system, SharedParameterPolicy)
        or system.detaching_shared_parameters
    ):
        return system.clone()
    tree = mark_tree_shared(system.parameters)
    return clone_spm_system(
        system, parameters=mark_tree_shared(copy_parameter_nodes(tree))
    )


class SPMSimulationMixin:
    """Keep forecast selection and receipts private to each simulation."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Core switches the baseline system after cloning its populations.
        baseline = self.branches.get("baseline")
        if baseline is not None:
            baseline._drop_holders_built_for_another_policy()
        self._rebind_holders()
        # Core sets ``trace`` before this simulation owns its policy state.
        self._isolate_parameter_tracing()
        # Every input path - situation builder, dataset loader, direct
        # set_input - has landed in the holder by now.
        self._record_county_input_types()

    @property
    def trace(self):
        return CoreSimulation.trace.fget(self)

    @trace.setter
    def trace(self, trace):
        CoreSimulation.trace.fset(self, trace)
        self._isolate_parameter_tracing()

    def _isolate_parameter_tracing(self):
        """Stop a traced request writing its tracer onto shared parameters."""
        if not self.trace:
            return
        policy = getattr(self, "tax_benefit_system", None)
        # Core sets ``trace`` before a new simulation owns its policy state,
        # both while constructing one and while cloning one, so leave the
        # original's system alone until this simulation has claimed its own.
        if policy is not None and getattr(policy, "simulation", None) is self:
            isolate_parameter_tracing(policy, self.tracer, self.branch_name)
        for branch in getattr(self, "branches", {}).values():
            branch._isolate_parameter_tracing()

    def get_branch(self, name="branch", clone_system=False):
        creating = name != self.branch_name and name not in self.branches
        branch = super().get_branch(name, clone_system)
        if creating:
            # A branch starts from what this simulation has calculated, its
            # behavioural-response measurements included, but keeps its own
            # copy (``clone`` emptied it): what either measures afterwards, the
            # other does not see.
            measurements = self.__dict__.get(BEHAVIORAL_RESPONSE_CACHE_ATTR)
            if measurements is not None:
                branch.__dict__[BEHAVIORAL_RESPONSE_CACHE_ATTR] = dict(measurements)
        # Core names the branch and hands it this simulation's tracer after
        # cloning, so re-prime the branch's root with what it ended up holding.
        branch._isolate_parameter_tracing()
        return branch

    def _rebind_holders(self):
        """Bind populations and cached holders to their branch's policy state."""
        self.tax_benefit_system.simulation = self
        variables = self.tax_benefit_system.variables
        for entity in self.tax_benefit_system.entities:
            population = self.populations[entity.key]
            population.entity = entity
            for name, holder in list(population._holders.items()):
                if name in variables:
                    holder.variable = variables[name]
                else:
                    # A reform-only variable has no holder in baseline policy.
                    del population._holders[name]
        # Core shallow-copies this metadata; detach it before pruning inputs
        # that exist only in the reform, so later cache invalidation is valid.
        self._user_input_keys = {
            key for key in self._user_input_keys if key[0] in variables
        }
        self.input_variables = [
            name for name in self.input_variables if name in variables
        ]
        for branch in self.branches.values():
            branch._rebind_holders()

    def _drop_holders_built_for_another_policy(self):
        """Drop holders whose storage this simulation's policy cannot use.

        A reform's baseline arm is a branch of the reform, so its holders were
        built for the reform's variables. Rebinding a holder to the baseline's
        variable keeps the holder's population and storage. A holder in
        another entity's population, or with storage for (or not for) an
        ``ETERNITY`` variable, therefore cannot hold the baseline's
        definition. Drop it with its recorded inputs, as core 3.32.21 and
        later do in ``_bind_to_tax_benefit_system``; core 3.32.8 keeps it.

        Only a baseline arm does this. ``apply_reform`` keeps a simulation's
        own inputs, as core's does.
        """
        variables = self.tax_benefit_system.variables
        dropped = set()
        for population in self.populations.values():
            for name, holder in list(population._holders.items()):
                variable = variables.get(name)
                if variable is not None and (
                    variable.entity.key != population.entity.key
                    or (variable.definition_period == periods_.ETERNITY)
                    != holder._memory_storage.is_eternal
                ):
                    del population._holders[name]
                    dropped.add(name)
        if dropped:
            self._user_input_keys = {
                key for key in self._user_input_keys if key[0] not in dropped
            }
            self.input_variables = [
                name for name in self.input_variables if name not in dropped
            ]

    def apply_reform(self, reform):
        policy = self.tax_benefit_system
        detaching = getattr(policy, "detaching_parameters", None)
        if detaching is None or policy.detaching_shared_parameters:
            # Either an ordinary system, or core recursing through a tuple of
            # reforms into this override again. Reading ``parameters`` inside
            # the armed window would itself trip the barrier and clone the
            # tree, which is exactly what a variable-only reform must not pay.
            super().apply_reform(reform)
            self._rebind_holders()
            return
        previous_children = getattr(policy.parameters, "children", None)
        with detaching():
            super().apply_reform(reform)
        self._adopt_detached_parameters(previous_children)
        # A detached tree is a fresh root, carrying none of the trace state
        # core wrote onto the one it replaced.
        self._isolate_parameter_tracing()
        self._rebind_holders()

    def _adopt_detached_parameters(self, previous_children):
        """Move branches off the pre-reform tree onto the detached copy.

        A branch created with ``clone_system=False`` shares its parent's policy
        state deliberately, so a reform the parent applies is a reform the
        branch runs under. Detaching would otherwise strand the branch on the
        unreformed tree.

        Branches are recognised by the children of their root node rather than
        by the root itself, because a traced branch holds a shallow copy of the
        root with those same children (see ``isolate_parameter_tracing``) and
        would never match on identity. An adopting branch keeps sharing - the
        tree now has more than one reader, so its own reform must detach rather
        than rewrite its parent's policy.
        """
        detached = self.tax_benefit_system.parameters
        if detached is None or detached.children is previous_children:
            return
        cache = self.tax_benefit_system._parameters_at_instant_cache
        for name, branch in self.branches.items():
            if name == "baseline":
                # The baseline branch holds unreformed policy by construction.
                continue
            policy = branch.tax_benefit_system
            tree = getattr(policy, "parameters", None)
            if tree is not None and tree.children is previous_children:
                # The detached tree now has a second reader.
                mark_tree_shared(detached)
                policy.parameters = detached
                policy._parameters_at_instant_cache = cache
                # A traced branch needs its own root back, with its own
                # at-instant cache, or its parameter receipts rejoin the
                # parent's.
                branch._isolate_parameter_tracing()
            branch._adopt_detached_parameters(previous_children)

    @property
    def spm_config(self):
        return spm_config(self.tax_benefit_system.spm_forecast_provider)

    def spm_provenance(self):
        return self.tax_benefit_system.spm_forecast_provider.provenance()

    def _prepare_spm_system(self, args, kwargs, config, start_instant):
        # Register the shared calculator variables before the input builder sees
        # new primitive role inputs. Cloning also isolates calculation receipts.
        arguments = signature(CoreSimulation.__init__).bind_partial(
            self, *args, **kwargs
        )
        supplied = arguments.arguments.get("tax_benefit_system")
        reform = arguments.arguments.get("reform")
        if supplied is None:
            if reform is not None:
                chosen = with_parameter_barrier(
                    self._reform_system(reform, config, start_instant)
                )
            else:
                # No reform and no supplied system: nothing distinguishes this
                # simulation's policy from the shared instance's, so keep its
                # warm parameter caches instead of rebuilding them.
                chosen = share_spm_policy(self.default_tax_benefit_system_instance)
        elif reform is not None:
            # Core applies the reform set to whatever system it is handed, so
            # the caller's own system must not be the one it reforms.
            chosen = with_parameter_barrier(
                clone_spm_system(supplied, copy_receipts=False)
            )
        else:
            # A caller that builds one system and runs many households through
            # it - the household API among them - keeps that system's warm
            # caches; only receipts and variable registration are private.
            chosen = share_spm_policy(supplied)
        # This is a new simulation, unlike clone() of an already calculated
        # simulation, so no previous calculation receipt belongs to it.
        if config is not None:
            chosen.spm_forecast_provider = create_spm_provider(config)
        arguments.arguments["tax_benefit_system"] = chosen

        # Core constructs a baseline branch for policy reforms. It must use the
        # same SPM selection while retaining baseline tax/benefit policy.
        if reform is not None:
            # The baseline branch holds unreformed policy, which is the shared
            # instance's own policy, so it shares rather than rebuilds it.
            baseline = share_spm_policy(self.default_tax_benefit_system_instance)
            baseline.spm_forecast_provider = chosen.spm_forecast_provider.snapshot()
            self.default_tax_benefit_system_instance = baseline
        # Country dataset interception also needs to see positional datasets.
        return (), {
            key: value for key, value in arguments.arguments.items() if key != "self"
        }

    def _reform_system(self, reform, config, start_instant):
        """The system ``default_tax_benefit_system(reform=...)`` would build.

        Derive it from the shared default system when that system can give
        the same result (``CountryTaxBenefitSystem.can_derive_reform_systems``),
        which skips loading and processing every parameter and variable file.
        Otherwise build it.
        """
        default = self.default_tax_benefit_system_instance
        can_derive = getattr(default, "can_derive_reform_systems", None)
        if (
            type(default) is self.default_tax_benefit_system
            and can_derive is not None
            and can_derive()
        ):
            return default.derive_reform_system(
                reform, start_instant=start_instant, spm=config
            )
        return self.default_tax_benefit_system(
            reform=reform, spm=config, start_instant=start_instant
        )

    def clone(self, debug=False, trace=False, clone_tax_benefit_system=True):
        """Retain cached-result receipts while isolating future calculations."""
        cloned = super().clone(debug=debug, trace=trace, clone_tax_benefit_system=False)
        if clone_tax_benefit_system:
            cloned.tax_benefit_system = clone_spm_system(self.tax_benefit_system)
        else:
            # Core branches may share policy state, but each calculation's
            # receipt belongs to that simulation's provider.
            cloned.tax_benefit_system = copy(self.tax_benefit_system)
            # Two systems now read this tree, so neither may write to it in
            # place: a branch's reform must not rewrite its parent's policy.
            mark_tree_shared(getattr(cloned.tax_benefit_system, "parameters", None))
            cloned.tax_benefit_system.spm_forecast_provider = (
                self.tax_benefit_system.spm_forecast_provider.snapshot(
                    copy_receipts=True
                )
            )
        cloned._rebind_holders()
        self._rebind_method_aliases(cloned)
        cloned._isolate_parameter_tracing()
        # Core copies the instance dictionary by reference, which shared this
        # simulation's measurements dictionary with the clone: a clone given
        # other inputs reused them, and what it measured reached this
        # simulation. A clone measures its own (``get_branch`` seeds a branch).
        cloned.__dict__.pop(BEHAVIORAL_RESPONSE_CACHE_ATTR, None)
        return cloned

    def _invalidate_all_caches(self):
        # Core purges cached formula output here (``apply_reform``,
        # ``subsample``); the measurements are formula output kept outside the
        # holders.
        self.__dict__.pop(BEHAVIORAL_RESPONSE_CACHE_ATTR, None)
        super()._invalidate_all_caches()

    def _rebind_method_aliases(self, cloned):
        """Point copied bound-method aliases at the clone, not the original.

        Core keeps backwards-compatibility aliases as bound methods on the
        instance (``self.calc = self.calculate``, ``self.df =
        self.calculate_dataframe``) and its ``clone`` copies the instance
        dictionary verbatim, so every alias on the clone still called the
        original simulation. ``clone.calc(...)`` therefore returned the
        original's values under the original's policy, and recorded the
        original's SPM receipts, while ``clone.calculate(...)`` - documented as
        the same call - returned the clone's. Rebind by method name so an alias
        core adds later is repaired too.
        """
        for name, value in list(cloned.__dict__.items()):
            if ismethod(value) and value.__self__ is self:
                cloned.__dict__[name] = getattr(cloned, value.__func__.__name__)

    def _record_county_input_types(self, period=None):
        """Tell this simulation's providers which counties were not text.

        The county a provider is asked for has already been stringified by the
        variable that reads the column, so the type has to be captured here,
        where the stored input is still whatever the caller supplied. Record it
        on this simulation's own provider and on its branches', because a
        reform simulation's baseline arm is handed a separate provider that
        never sees an input of its own.

        Each simulation records the county it reads itself, not the one this
        simulation was handed. A branch stores its inputs under its own name,
        and its holders start as a copy of what its parent held when it was
        created, so an input set on a branch never reaches its parent, and one
        set on the parent afterwards never reaches the branch. Recording one
        array across the family let a branch's mistyped county escape (a read
        without the branch name saw the parent's text), kept rejecting a branch
        that corrected its own county, and let a later parent input overwrite
        a branch's record of a county the branch still reads.
        """
        for simulation in self._simulation_family():
            simulation._record_own_county_input_types(period)

    def _record_own_county_input_types(self, period=None):
        """Record which counties this simulation itself reads as non-text."""
        record = getattr(
            self.tax_benefit_system.spm_forecast_provider,
            "record_county_input_types",
            None,
        )
        if record is None:
            return
        holder = self.get_holder("county_fips")
        if period is None:
            # A branch's holder lists a period once per branch that stored it.
            periods = dict.fromkeys(holder.get_known_periods())
        else:
            periods = [periods_.period(period)]
        for known_period in periods:
            # The array this simulation's formulas read: its own input, else
            # its nearest ancestor's, else the default branch's.
            array = holder.get_array(known_period, self.branch_name)
            if array is None:
                continue
            # A real text dtype cannot be hiding an integer, but it still
            # replaces whatever this year's record held before.
            record(
                int(known_period.start.year),
                () if array.dtype.kind in "SU" else array,
            )

    def _simulation_family(self):
        """This simulation and every branch descended from it."""
        yield self
        for branch in getattr(self, "branches", {}).values():
            yield from branch._simulation_family()

    def subsample(self, *args, **kwargs):
        pre_slots = getattr(self, "_inferred_geo_slots", None)
        pre_coarse = getattr(self, "_coarse_geo_slots", None)
        pre_barriers = getattr(self, "_geo_barrier_slots", None)
        pre_explicit_moves = getattr(self, "_explicit_move_slots", None)
        pre_inherited_outlying = getattr(
            self, "_inherited_outlying_substate_slots", None
        )
        pre_ds_constraints = getattr(self, "_dataset_year_geo_constraints", None)
        pre_coarse_constraints = getattr(self, "_coarse_geo_constraints", None)
        saved_inferred_blocks = {}
        saved_inferred_geo_cols = []
        inferred_hh_ids = {}
        coarse_hh_ids = {}
        barrier_hh_ids = {}
        explicit_move_hh_ids = {}
        inherited_outlying_hh_ids = {}
        ds_constraint_hh_ids = {}
        coarse_constraint_hh_ids = {}
        hh_id_holder = (
            self.get_holder("household_id")
            if (
                pre_slots
                or pre_coarse
                or pre_barriers
                or pre_explicit_moves
                or pre_inherited_outlying
                or pre_ds_constraints
                or pre_coarse_constraints
            )
            and "household_id" in self.tax_benefit_system.variables
            else None
        )
        import numpy as np

        fallback_hh_ids = (
            np.asarray(self.populations["household"].ids).tolist()
            if "household" in self.populations
            else None
        )
        phh_id_holder = (
            self.get_holder("person_household_id")
            if (
                pre_slots
                or pre_coarse
                or pre_barriers
                or pre_explicit_moves
                or pre_inherited_outlying
                or pre_ds_constraints
                or pre_coarse_constraints
            )
            and "person_household_id" in self.tax_benefit_system.variables
            else None
        )

        def _resolve_hh_ids_for_year(hh_h, hh_ps, phh_h, phh_ps, y_str: str, fallback):
            hh_arr = None
            if hh_h is not None:
                if y_str != "__scalar__":
                    p_obj = periods_.period(y_str)
                    hh_arr = hh_h.get_array(p_obj, self.branch_name)
                if hh_arr is None and hh_ps:
                    hh_arr = hh_h.get_array(hh_ps[0], self.branch_name)
            if hh_arr is not None:
                return np.asarray(hh_arr).tolist()
            if phh_h is not None and "household" in self.populations:
                phh_arr = None
                if y_str != "__scalar__":
                    p_obj = periods_.period(y_str)
                    phh_arr = phh_h.get_array(p_obj, self.branch_name)
                if phh_arr is None and phh_ps:
                    phh_arr = phh_h.get_array(phh_ps[0], self.branch_name)
                if phh_arr is not None:
                    n_hh = self.populations["household"].count
                    members_hh = np.asarray(
                        self.populations["household"].members_entity_id
                    ).tolist()
                    phh_list = np.asarray(phh_arr).tolist()
                    out = list(fallback) if fallback is not None else [None] * n_hh
                    seen: set[int] = set()
                    for p_i, hh_i in enumerate(members_hh):
                        if (
                            0 <= hh_i < n_hh
                            and hh_i not in seen
                            and p_i < len(phh_list)
                        ):
                            out[hh_i] = phh_list[p_i]
                            seen.add(hh_i)
                    return out
            return fallback

        if (
            pre_slots
            or pre_coarse
            or pre_barriers
            or pre_explicit_moves
            or pre_inherited_outlying
            or pre_ds_constraints
            or pre_coarse_constraints
        ) and (
            hh_id_holder is not None
            or phh_id_holder is not None
            or fallback_hh_ids is not None
        ):
            known_hh_ps = (
                sorted(hh_id_holder.get_known_periods(), key=lambda p: p.start)
                if hh_id_holder is not None
                else []
            )
            known_phh_ps = (
                sorted(phh_id_holder.get_known_periods(), key=lambda p: p.start)
                if phh_id_holder is not None
                else []
            )

            def _hh_ids_for_year(y_str: str):
                return _resolve_hh_ids_for_year(
                    hh_id_holder,
                    known_hh_ps,
                    phh_id_holder,
                    known_phh_ps,
                    y_str,
                    fallback_hh_ids,
                )

            def _capture_slot_hh_ids(slot_map, *, keep_empty_keys: bool = False):
                captured = {}
                for y_str, old_idxs in (slot_map or {}).items():
                    if not old_idxs and not keep_empty_keys:
                        continue
                    hh_list = _hh_ids_for_year(y_str)
                    if hh_list is None:
                        continue
                    ids_at_y = {hh_list[i] for i in old_idxs if 0 <= i < len(hh_list)}
                    if ids_at_y or keep_empty_keys:
                        captured[y_str] = ids_at_y
                return captured

            inferred_hh_ids = _capture_slot_hh_ids(pre_slots)
            coarse_hh_ids = _capture_slot_hh_ids(pre_coarse, keep_empty_keys=True)
            barrier_hh_ids = _capture_slot_hh_ids(pre_barriers)
            explicit_move_hh_ids = _capture_slot_hh_ids(pre_explicit_moves)
            inherited_outlying_hh_ids = _capture_slot_hh_ids(pre_inherited_outlying)
            for y_str, row_map in (pre_ds_constraints or {}).items():
                if not row_map:
                    continue
                hh_list = _hh_ids_for_year(y_str)
                if hh_list is None:
                    continue
                cap_y = {
                    hh_list[i]: dict(c_dict)
                    for i, c_dict in row_map.items()
                    if 0 <= i < len(hh_list) and c_dict
                }
                if cap_y:
                    ds_constraint_hh_ids[y_str] = cap_y
            for y_str, row_map in (pre_coarse_constraints or {}).items():
                if not row_map:
                    continue
                hh_list = _hh_ids_for_year(y_str)
                if hh_list is None:
                    continue
                cap_y = {
                    hh_list[i]: dict(c_dict)
                    for i, c_dict in row_map.items()
                    if 0 <= i < len(hh_list) and c_dict
                }
                if cap_y:
                    coarse_constraint_hh_ids[y_str] = cap_y
        bg_holder = (
            self.get_holder("block_geoid")
            if pre_slots and "block_geoid" in self.tax_benefit_system.variables
            else None
        )
        prev_loading = getattr(self, "_loading_dataset", False)
        self._loading_dataset = True
        reconciled_geo = False
        try:
            # Temporarily revert inferred carry-forward block_geoid AND any
            # patched mixed-column derived geography slots to blank so Core's
            # subsample exports the true underlying blank slots, then
            # reconcile_dataset_geography re-derives carries & _inferred_geo_slots
            # on the exact retained rows without turning patched values into
            # explicit constraints.
            if pre_slots:
                import numpy as np
                from policyengine_us.tools.geography.block_resolver import (
                    GEOGRAPHY_CONSTRAINT_VARIABLES,
                )

                for y_str, old_idxs in pre_slots.items():
                    if not old_idxs:
                        continue
                    p_obj = periods_.period(y_str)
                    if bg_holder is not None:
                        bg_is_inp = getattr(bg_holder, "_is_input", None)
                        arr = bg_holder.get_array(p_obj, self.branch_name)
                        if arr is not None and (
                            bg_is_inp is None or bg_is_inp(p_obj, self.branch_name)
                        ):
                            arr_copy = np.asarray(arr).copy()
                            saved_inferred_blocks[p_obj] = arr_copy
                            reverted = [
                                "" if idx in old_idxs else v
                                for idx, v in enumerate(arr_copy.tolist())
                            ]
                            bg_holder._set(
                                p_obj,
                                np.array(reverted, dtype=str),
                                self.branch_name,
                                is_input=True,
                            )
                    for g_var in GEOGRAPHY_CONSTRAINT_VARIABLES:
                        if g_var in ("block_geoid", "state_code", "state_name"):
                            continue
                        if g_var not in self.tax_benefit_system.variables:
                            continue
                        g_holder = self.get_holder(g_var)
                        g_is_inp = getattr(g_holder, "_is_input", None)
                        if g_is_inp is not None and not g_is_inp(
                            p_obj, self.branch_name
                        ):
                            continue
                        g_arr = g_holder.get_array(p_obj, self.branch_name)
                        if g_arr is None:
                            continue
                        saved_inferred_geo_cols.append((g_holder, p_obj, g_arr.copy()))
                        var_def = self.tax_benefit_system.variables[g_var]
                        if g_var in ("state_fips", "congressional_district_geoid"):
                            g_new = np.asarray(g_arr).copy()
                            for idx in old_idxs:
                                if 0 <= idx < len(g_new):
                                    g_new[idx] = 0
                            g_holder._set(p_obj, g_new, self.branch_name, is_input=True)
                        elif getattr(var_def, "value_type", None) is bool:
                            g_new = np.asarray(g_arr, dtype=bool).copy()
                            for idx in old_idxs:
                                if 0 <= idx < len(g_new):
                                    g_new[idx] = False
                            g_holder._set(p_obj, g_new, self.branch_name, is_input=True)
                        elif getattr(var_def, "possible_values", None) is not None:
                            enum_cls = var_def.possible_values
                            if "UNKNOWN" in getattr(enum_cls, "_member_map_", {}):
                                unk_idx = enum_cls.UNKNOWN.index
                                g_new = g_arr.copy()
                                for idx in old_idxs:
                                    if 0 <= idx < len(g_new):
                                        g_new[idx] = unk_idx
                                g_holder._set(
                                    p_obj, g_new, self.branch_name, is_input=True
                                )
                        else:
                            g_list = np.asarray(g_arr).tolist()
                            g_rev = [
                                "" if idx in old_idxs else v
                                for idx, v in enumerate(g_list)
                            ]
                            g_holder._set(
                                p_obj,
                                np.array(g_rev, dtype=str),
                                self.branch_name,
                                is_input=True,
                            )
                self._inferred_geo_slots = {}
            try:
                result = super().subsample(*args, **kwargs)
            except Exception:
                if bg_holder is not None:
                    for p_obj, orig_arr in saved_inferred_blocks.items():
                        bg_holder._set(p_obj, orig_arr, self.branch_name, is_input=True)
                    self._inferred_geo_slots = pre_slots
                for g_holder, p_obj, orig_g_arr in saved_inferred_geo_cols:
                    g_holder._set(p_obj, orig_g_arr, self.branch_name, is_input=True)
                if pre_barriers is not None:
                    self._geo_barrier_slots = pre_barriers
                if pre_explicit_moves is not None:
                    self._explicit_move_slots = pre_explicit_moves
                if pre_inherited_outlying is not None:
                    self._inherited_outlying_substate_slots = pre_inherited_outlying
                if pre_ds_constraints is not None:
                    self._dataset_year_geo_constraints = pre_ds_constraints
                if pre_coarse_constraints is not None:
                    self._coarse_geo_constraints = pre_coarse_constraints
                raise
            remapped_inferred = {}
            remapped_coarse = {}
            remapped_barriers = {}
            remapped_explicit_moves = {}
            remapped_inherited_outlying = {}
            remapped_ds_constraints = {}
            remapped_coarse_constraints = {}
            if (
                inferred_hh_ids
                or coarse_hh_ids
                or barrier_hh_ids
                or explicit_move_hh_ids
                or inherited_outlying_hh_ids
                or ds_constraint_hh_ids
                or coarse_constraint_hh_ids
            ) and (
                "household_id" in self.tax_benefit_system.variables
                or "household" in self.populations
            ):
                new_hh_holder = (
                    self.get_holder("household_id")
                    if "household_id" in self.tax_benefit_system.variables
                    else None
                )
                new_hh_ps = (
                    sorted(new_hh_holder.get_known_periods(), key=lambda p: p.start)
                    if new_hh_holder is not None
                    else []
                )
                new_phh_holder = (
                    self.get_holder("person_household_id")
                    if "person_household_id" in self.tax_benefit_system.variables
                    else None
                )
                new_phh_ps = (
                    sorted(new_phh_holder.get_known_periods(), key=lambda p: p.start)
                    if new_phh_holder is not None
                    else []
                )
                new_fallback_hh_ids = (
                    np.asarray(self.populations["household"].ids).tolist()
                    if "household" in self.populations
                    else None
                )

                def _new_hh_ids_for_year(y_str: str):
                    return _resolve_hh_ids_for_year(
                        new_hh_holder,
                        new_hh_ps,
                        new_phh_holder,
                        new_phh_ps,
                        y_str,
                        new_fallback_hh_ids,
                    )

                def _remap_slot_hh_ids(captured, *, keep_empty_keys: bool = False):
                    remapped = {}
                    for y_str, ids_at_y in captured.items():
                        new_list = _new_hh_ids_for_year(y_str)
                        if new_list is None:
                            continue
                        new_idxs = {
                            i for i, hid in enumerate(new_list) if hid in ids_at_y
                        }
                        if new_idxs or keep_empty_keys:
                            remapped[y_str] = new_idxs
                    return remapped

                remapped_inferred = _remap_slot_hh_ids(inferred_hh_ids)
                remapped_coarse = _remap_slot_hh_ids(
                    coarse_hh_ids, keep_empty_keys=True
                )
                remapped_barriers = _remap_slot_hh_ids(barrier_hh_ids)
                remapped_explicit_moves = _remap_slot_hh_ids(explicit_move_hh_ids)
                remapped_inherited_outlying = _remap_slot_hh_ids(
                    inherited_outlying_hh_ids
                )
                for y_str, cap_y in ds_constraint_hh_ids.items():
                    new_list = _new_hh_ids_for_year(y_str)
                    if new_list is None:
                        continue
                    new_map = {
                        i: dict(cap_y[hid])
                        for i, hid in enumerate(new_list)
                        if hid in cap_y
                    }
                    if new_map:
                        remapped_ds_constraints[y_str] = new_map
                for y_str, cap_y in coarse_constraint_hh_ids.items():
                    new_list = _new_hh_ids_for_year(y_str)
                    if new_list is None:
                        continue
                    new_map = {
                        i: dict(cap_y[hid])
                        for i, hid in enumerate(new_list)
                        if hid in cap_y
                    }
                    if new_map:
                        remapped_coarse_constraints[y_str] = new_map
            if pre_coarse is not None:
                self._coarse_geo_slots = remapped_coarse
            if pre_coarse_constraints is not None:
                self._coarse_geo_constraints = remapped_coarse_constraints
            self._geo_barrier_slots = remapped_barriers
            self._explicit_move_slots = remapped_explicit_moves
            self._inherited_outlying_substate_slots = remapped_inherited_outlying
            self._dataset_year_geo_constraints = remapped_ds_constraints
            if (
                saved_inferred_blocks
                or saved_inferred_geo_cols
                or remapped_barriers
                or remapped_explicit_moves
                or remapped_inherited_outlying
                or remapped_ds_constraints
            ):
                from policyengine_us.tools.geography.block_resolver import (
                    reconcile_dataset_geography,
                )

                reconcile_dataset_geography(
                    self,
                    preserve_barriers=remapped_barriers,
                    preserve_explicit_moves=remapped_explicit_moves,
                    preserve_dataset_constraints=remapped_ds_constraints,
                    preserve_inferred_only=remapped_inferred,
                )
                reconciled_geo = True
        finally:
            self._loading_dataset = prev_loading
        baseline = self.branches.get("baseline")
        if baseline is not None:
            # Core rebuilds the baseline arm by branching this simulation before
            # post-subsample geography reconciliation runs. When geography was
            # reconciled (or barrier/move slots were remapped), rebuild baseline
            # from the reconciled simulation using its original baseline policy
            # so baseline shares the exact reconciled anchors and barriers.
            if reconciled_geo or pre_barriers or pre_explicit_moves or pre_coarse:
                baseline_tbs = baseline.tax_benefit_system
                del self.branches["baseline"]
                baseline = self.get_branch("baseline")
                baseline.trace = self.trace
                baseline.tracer = self.tracer
                baseline.tax_benefit_system = baseline_tbs
                baseline._bind_to_tax_benefit_system()
                baseline.input_variables = list(self.input_variables)
                baseline._inferred_geo_slots = {
                    k: set(v)
                    for k, v in (
                        getattr(self, "_inferred_geo_slots", None) or {}
                    ).items()
                }
                baseline._coarse_geo_slots = {
                    k: set(v)
                    for k, v in (getattr(self, "_coarse_geo_slots", None) or {}).items()
                }
                baseline._coarse_geo_constraints = {
                    k: {rk: dict(rv) for rk, rv in v.items()}
                    for k, v in (
                        getattr(self, "_coarse_geo_constraints", None) or {}
                    ).items()
                }
                baseline._geo_barrier_slots = {
                    k: set(v)
                    for k, v in (
                        getattr(self, "_geo_barrier_slots", None) or {}
                    ).items()
                }
                baseline._explicit_move_slots = {
                    k: set(v)
                    for k, v in (
                        getattr(self, "_explicit_move_slots", None) or {}
                    ).items()
                }
                baseline._dataset_year_geo_constraints = {
                    k: {rk: dict(rv) for rk, rv in v.items()}
                    for k, v in (
                        getattr(self, "_dataset_year_geo_constraints", None) or {}
                    ).items()
                }
                if getattr(self, "baseline", None) is not None:
                    self.baseline = baseline
            baseline.baseline = None
            baseline._drop_holders_built_for_another_policy()
            baseline._rebind_holders()
            baseline._isolate_parameter_tracing()
        # Core hands the rebuilt baseline arm the previous arm's policy and so
        # its provider, which recorded the counties the previous arm read.
        # Record what every simulation in the family reads now.
        self._record_county_input_types()
        return result

    def _is_exportable_input_variable(self, variable_name: str) -> bool:
        if super()._is_exportable_input_variable(variable_name):
            return True
        from policyengine_us.tools.geography.block_resolver import (
            GEOGRAPHY_CONSTRAINT_VARIABLES,
        )

        if variable_name in GEOGRAPHY_CONSTRAINT_VARIABLES:
            return len(self._get_set_input_periods(variable_name)) > 0
        return False

    def to_input_dataframe(self, include_computed_variables: bool = False):
        frame = super().to_input_dataframe(
            include_computed_variables=include_computed_variables
        )
        if include_computed_variables:
            return frame
        if "person" in self.populations and len(frame) == len(
            self.populations["person"].ids
        ):
            year_suffixes = sorted(
                {
                    str(c).split("__", 1)[1][:4]
                    for c in frame.columns
                    if "__" in str(c) and str(c).split("__", 1)[1][:4].isdigit()
                }
            )
            pid_holder = (
                self.get_holder("person_id")
                if "person_id" in self.tax_benefit_system.variables
                else None
            )
            pid_years = set(year_suffixes)
            if pid_holder is not None:
                for kp in pid_holder.get_known_periods():
                    if (
                        pid_holder.get_array(kp, self.branch_name) is not None
                        or pid_holder.get_array(kp) is not None
                    ):
                        pid_years.add(str(kp.start.year))
            target_id_years = (
                sorted(pid_years)
                if pid_years
                else [str(self.default_calculation_period)[:4]]
            )
            missing_id_years = (
                []
                if "person_id" in frame.columns
                else [
                    y for y in target_id_years if f"person_id__{y}" not in frame.columns
                ]
            )
            if missing_id_years:
                frame = frame.copy()
                for id_year in missing_id_years:
                    pid_vals = None
                    if pid_holder is not None:
                        pid_vals = pid_holder.get_array(id_year, self.branch_name)
                        if pid_vals is None:
                            pid_vals = pid_holder.get_array(id_year)
                    if pid_vals is None:
                        pid_vals = self.populations["person"].ids
                    elif len(pid_vals) != len(frame):
                        # Ids of another length cannot belong to these
                        # people, so refuse rather than substitute.
                        raise ValueError(
                            f"person_id for {id_year} holds {len(pid_vals)} "
                            f"ids but the simulation has {len(frame)} people; "
                            f"cannot export person_id__{id_year}."
                        )
                    frame[f"person_id__{id_year}"] = pid_vals
        inferred_slots = getattr(self, "_inferred_geo_slots", None) or {}
        inherited_outlying_slots = (
            getattr(self, "_inherited_outlying_substate_slots", None) or {}
        )
        ds_constraints = getattr(self, "_dataset_year_geo_constraints", None) or {}
        coarse_slots = getattr(self, "_coarse_geo_slots", None) or {}
        coarse_constraints = getattr(self, "_coarse_geo_constraints", None) or {}
        if (
            not inferred_slots
            and not inherited_outlying_slots
            and not ds_constraints
            and not coarse_slots
        ) or "household" not in self.populations:
            return frame
        from policyengine_us.tools.geography.block_resolver import (
            GEOGRAPHY_CONSTRAINT_VARIABLES,
        )

        geo_years = sorted(
            {
                str(col).split("__", 1)[1][:4]
                for col in frame.columns
                if "__" in str(col)
                and str(col).split("__", 1)[0] in GEOGRAPHY_CONSTRAINT_VARIABLES
                and len(str(col).split("__", 1)[1]) >= 4
            }
        )
        hh_idx_per_person = self.populations["household"].members_entity_id
        hh_idx_list = hh_idx_per_person.tolist()
        if len(geo_years) >= 2 and inferred_slots:
            import numpy as np

            earliest_geo_y = geo_years[0]
            for col in list(frame.columns):
                col_s = str(col)
                if "__" not in col_s:
                    continue
                base_var, period_part = col_s.split("__", 1)
                if base_var not in GEOGRAPHY_CONSTRAINT_VARIABLES:
                    continue
                y_str = period_part[:4]
                if y_str <= earliest_geo_y:
                    continue
                inf_idxs = inferred_slots.get(y_str)
                if not inf_idxs:
                    continue
                var_def = self.tax_benefit_system.variables.get(base_var)
                if base_var in ("state_fips", "congressional_district_geoid"):
                    vals = frame[col].to_numpy().copy()
                    changed = False
                    for p_i, hh_i in enumerate(hh_idx_list):
                        if hh_i in inf_idxs and vals[p_i] != 0:
                            vals[p_i] = 0
                            changed = True
                    if changed:
                        frame[col] = vals
                elif getattr(var_def, "value_type", None) is bool:
                    vals = frame[col].to_numpy(dtype=bool).copy()
                    changed = False
                    for p_i, hh_i in enumerate(hh_idx_list):
                        if hh_i in inf_idxs and vals[p_i]:
                            vals[p_i] = False
                            changed = True
                    if changed:
                        frame[col] = vals
                elif base_var in ("state_code", "state_name"):
                    # StateCode/StateName enums have no UNKNOWN member; move
                    # non-inferred rows into state_code_str so inferred rows stay
                    # blank "" on reload instead of becoming explicit constraints.
                    scs_col = f"state_code_str__{period_part}"
                    raw_vals = frame[col].to_numpy(dtype=object).tolist()
                    from microcosm.geo.countries.us import (
                        MILITARY_POSTAL_STATE_NAMES,
                        STATE_FIPS_TO_CODE,
                        STATE_FULL_NAME_TO_FIPS,
                    )

                    scs_vals = (
                        frame[scs_col].to_numpy(dtype=object).copy()
                        if scs_col in frame.columns
                        else np.full(len(frame), "", dtype=object)
                    )
                    for p_i, hh_i in enumerate(hh_idx_list):
                        if hh_i in inf_idxs:
                            continue
                        if scs_vals[p_i]:
                            continue
                        sv = str(raw_vals[p_i] or "").strip().upper()
                        if sv in MILITARY_POSTAL_STATE_NAMES:
                            scs_vals[p_i] = MILITARY_POSTAL_STATE_NAMES[sv]
                        elif sv in STATE_FULL_NAME_TO_FIPS:
                            scs_vals[p_i] = STATE_FIPS_TO_CODE[
                                STATE_FULL_NAME_TO_FIPS[sv]
                            ]
                        elif len(sv) == 2:
                            scs_vals[p_i] = sv
                    frame[scs_col] = scs_vals
                    frame = frame.drop(columns=[col])
                elif getattr(var_def, "possible_values", None) is not None and (
                    "UNKNOWN" in getattr(var_def.possible_values, "_member_map_", {})
                ):
                    vals = frame[col].to_numpy(dtype=object).copy()
                    changed = False
                    for p_i, hh_i in enumerate(hh_idx_list):
                        if hh_i in inf_idxs and str(vals[p_i] or "") != "UNKNOWN":
                            vals[p_i] = "UNKNOWN"
                            changed = True
                    if changed:
                        frame[col] = vals
                else:
                    vals = frame[col].to_numpy(dtype=object).copy()
                    changed = False
                    for p_i, hh_i in enumerate(hh_idx_list):
                        if hh_i in inf_idxs and vals[p_i]:
                            vals[p_i] = ""
                            changed = True
                    if changed:
                        frame[col] = vals
        if inherited_outlying_slots:
            for col in list(frame.columns):
                col_s = str(col)
                if "__" not in col_s:
                    continue
                base_var, period_part = col_s.split("__", 1)
                if base_var not in ("county_fips", "zip_code", "three_digit_zip_code"):
                    continue
                y_str = period_part[:4]
                inh_idxs = inherited_outlying_slots.get(y_str)
                if not inh_idxs:
                    continue
                vals = frame[col].to_numpy(dtype=object).copy()
                changed = False
                for p_i, hh_i in enumerate(hh_idx_list):
                    if hh_i in inh_idxs and vals[p_i]:
                        vals[p_i] = ""
                        changed = True
                if changed:
                    if all(not str(v or "").strip() for v in vals.tolist()):
                        frame = frame.drop(columns=[col])
                    else:
                        frame[col] = vals
        if coarse_slots:
            import numpy as np

            _coarse_keep_vars = frozenset(
                {
                    "state_fips",
                    "state_code",
                    "state_name",
                    "state_code_str",
                    "county_fips",
                    "county",
                    "county_str",
                }
            )
            stripped_periods: dict[str, set[int]] = {}
            fallback_cf_by_period: dict[str, dict[int, str]] = {}
            for col in list(frame.columns):
                col_s = str(col)
                if "__" not in col_s:
                    continue
                base_var, period_part = col_s.split("__", 1)
                if (
                    base_var not in GEOGRAPHY_CONSTRAINT_VARIABLES
                    or base_var in _coarse_keep_vars
                ):
                    continue
                y_str = period_part[:4]
                c_idxs = coarse_slots.get(y_str)
                if not c_idxs:
                    continue
                var_def = self.tax_benefit_system.variables.get(base_var)
                row_cc_map = coarse_constraints.get(y_str) or {}
                changed = False
                if base_var == "congressional_district_geoid":
                    vals = frame[col].to_numpy().copy()
                    for p_i, hh_i in enumerate(hh_idx_list):
                        if hh_i in c_idxs and vals[p_i] != 0:
                            vals[p_i] = 0
                            changed = True
                            stripped_periods.setdefault(period_part, set()).add(hh_i)
                    if changed:
                        if all(int(v) == 0 for v in vals.tolist()):
                            frame = frame.drop(columns=[col])
                        else:
                            frame[col] = vals
                elif getattr(var_def, "value_type", None) is bool:
                    vals = frame[col].to_numpy(dtype=bool).copy()
                    for p_i, hh_i in enumerate(hh_idx_list):
                        if hh_i in c_idxs and vals[p_i]:
                            vals[p_i] = False
                            changed = True
                            stripped_periods.setdefault(period_part, set()).add(hh_i)
                    if changed:
                        if not any(vals.tolist()):
                            frame = frame.drop(columns=[col])
                        else:
                            frame[col] = vals
                elif getattr(var_def, "possible_values", None) is not None and (
                    "UNKNOWN" in getattr(var_def.possible_values, "_member_map_", {})
                ):
                    vals = frame[col].to_numpy(dtype=object).copy()
                    for p_i, hh_i in enumerate(hh_idx_list):
                        if hh_i in c_idxs and str(vals[p_i] or "") != "UNKNOWN":
                            vals[p_i] = "UNKNOWN"
                            changed = True
                            stripped_periods.setdefault(period_part, set()).add(hh_i)
                    if changed:
                        if all(str(v or "") == "UNKNOWN" for v in vals.tolist()):
                            frame = frame.drop(columns=[col])
                        else:
                            frame[col] = vals
                else:
                    vals = frame[col].to_numpy(dtype=object).copy()
                    for p_i, hh_i in enumerate(hh_idx_list):
                        if hh_i not in c_idxs:
                            continue
                        val_s = str(vals[p_i] or "").strip()
                        if not val_s or val_s.upper() == "UNKNOWN":
                            continue
                        vals[p_i] = ""
                        changed = True
                        stripped_periods.setdefault(period_part, set()).add(hh_i)
                        if (
                            base_var == "block_geoid"
                            and hh_i not in row_cc_map
                            and len(val_s) >= 5
                            and val_s[:5].isdigit()
                        ):
                            fallback_cf_by_period.setdefault(period_part, {})[p_i] = (
                                val_s[:5]
                            )
                    if changed:
                        if all(not str(v or "").strip() for v in vals.tolist()):
                            frame = frame.drop(columns=[col])
                        else:
                            frame[col] = vals
            for period_part, stripped_hhs in stripped_periods.items():
                y_str = period_part[:4]
                row_cc_map = coarse_constraints.get(y_str) or {}
                if row_cc_map:
                    cc_vars = sorted(
                        {
                            k
                            for hh_k, c_dict in row_cc_map.items()
                            if hh_k in stripped_hhs
                            for k in c_dict
                        }
                    )
                    for c_var in cc_vars:
                        if c_var not in self.tax_benefit_system.variables:
                            continue
                        c_col = f"{c_var}__{period_part}"
                        is_int_var = c_var in (
                            "state_fips",
                            "congressional_district_geoid",
                        )
                        if c_col in frame.columns:
                            c_vals = (
                                frame[c_col].to_numpy().copy()
                                if is_int_var
                                else frame[c_col].to_numpy(dtype=object).copy()
                            )
                        else:
                            c_vals = (
                                np.zeros(len(frame), dtype=np.int64)
                                if is_int_var
                                else np.full(len(frame), "", dtype=object)
                            )
                        for p_i, hh_i in enumerate(hh_idx_list):
                            if hh_i in stripped_hhs:
                                rc = row_cc_map.get(hh_i)
                                if rc and c_var in rc:
                                    c_vals[p_i] = rc[c_var]
                        frame[c_col] = c_vals
                fallback_cf = fallback_cf_by_period.get(period_part)
                if fallback_cf:
                    cf_col = f"county_fips__{period_part}"
                    cf_vals = (
                        frame[cf_col].to_numpy(dtype=object).copy()
                        if cf_col in frame.columns
                        else np.full(len(frame), "", dtype=object)
                    )
                    for p_i, cf5 in fallback_cf.items():
                        if not str(cf_vals[p_i] or "").strip():
                            cf_vals[p_i] = cf5
                    frame[cf_col] = cf_vals
        if ds_constraints:
            import numpy as np

            for y_str, row_map in sorted(ds_constraints.items()):
                if not row_map:
                    continue
                c_vars = sorted({k for c_dict in row_map.values() for k in c_dict})
                for c_var in c_vars:
                    if c_var not in self.tax_benefit_system.variables:
                        continue
                    col_name = f"{c_var}__{y_str}"
                    is_int_var = c_var in ("state_fips", "congressional_district_geoid")
                    if col_name in frame.columns:
                        vals = (
                            frame[col_name].to_numpy().copy()
                            if is_int_var
                            else frame[col_name].to_numpy(dtype=object).copy()
                        )
                    else:
                        vals = (
                            np.zeros(len(frame), dtype=np.int64)
                            if is_int_var
                            else np.full(len(frame), "", dtype=object)
                        )
                    for p_i, hh_i in enumerate(hh_idx_list):
                        row_c = row_map.get(hh_i)
                        if row_c and c_var in row_c:
                            vals[p_i] = row_c[c_var]
                    frame[col_name] = vals
        return frame

    def set_input(self, variable_name, period, value):
        # Core's loader calls set_input for every dataset format. Reject saved
        # measurement/resource outputs here without loading the population twice.
        # Household situation overrides remain available for model unit tests;
        # public consumers validate their household input contract separately.
        if (
            getattr(self, "is_over_dataset", False)
            and variable_name in REJECTED_DATASET_INPUTS
        ):
            raise ValueError(
                f"Dataset supplies formula-owned SPM output {variable_name}. "
                "Use primitive inputs and retain observed outputs under report-only names."
            )
        result = super().set_input(variable_name, period, value)
        # Core snapshots input_variables during construction, but later
        # explicit inputs must also survive counterfactual branches. Keep
        # only stored inputs; neutralized and expired writes are ignored.
        input_variables = getattr(self, "input_variables", None)
        if input_variables is not None and variable_name not in input_variables:
            holder = self.get_holder(variable_name)
            variable = holder.variable
            input_period = periods_.period(period)
            if (
                not variable.is_neutralized
                and (variable.end is None or input_period.start.date <= variable.end)
                and any(
                    branch_name == self.branch_name
                    for branch_name, _ in holder.get_known_branch_periods()
                )
            ):
                # Core shallow-copies metadata when branching. Assign a new
                # list so this input cannot change another branch's registry.
                self.input_variables = [*input_variables, variable_name]
        if variable_name == "county_fips":
            self._record_county_input_types(period)
        return result
