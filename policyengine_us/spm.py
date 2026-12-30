"""Explicit, serializable selection of the canonical SPM forecast.

The calculator owns measurement formulas. The country owns model construction,
input handling and policy resources. Thresholds and poverty require a county
code unless callers select national or metropolitan geography. Household
housing caps also accept an entered county name and otherwise use national
measurement when the code is missing.
"""

import copyreg
import numbers
import re
import weakref
from collections.abc import Mapping
from contextlib import contextmanager
from copy import copy, deepcopy
from decimal import Decimal
from functools import lru_cache, wraps
from inspect import signature

import numpy as np
from policyengine_core import periods as periods_
from policyengine_core.errors.read_only_simulation_error import refuse_on_read_only
from policyengine_core.parameters import Parameter, ParameterScale
from policyengine_core.parameters.parameter_node import change_counting_nodes
from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_core.taxbenefitsystems import TaxBenefitSystem
from spm_calculator.errors import SPMInputError
from spm_calculator.policyengine_adapter import (
    FORMULA_OWNED_INPUTS,
    PolicyEngineSPMProvider,
)
from spm_calculator.rolling_forecast import load_forecast

from policyengine_us.tools.social_security_inputs import is_attached_baseline_arm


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

# County FIPS keeps its lazy SPM_GEOGRAPHY_REQUIRED diagnostic.
GEOGRAPHY_CODE_WIDTHS = {
    "block_geoid": 15,
    "cbsa_code": 5,
    "place_fips": 5,
    "puma": 5,
    "three_digit_zip_code": 3,
    "tract_geoid": 11,
    "zcta": 5,
    "zip_code": 5,
}

TEXT_GEOGRAPHY_INPUT_FORMS = {
    **{
        name: f"text or an exact nonnegative whole number with at most {width} digits"
        for name, width in GEOGRAPHY_CODE_WIDTHS.items()
    },
    "county_str": 'a county name string (for example "AUTAUGA_COUNTY_AL")',
    "sldl": 'a three-character string (for example "001")',
    "sldu": 'a three-character string (for example "001")',
    "state_code_str": 'a two-letter string (for example "CA")',
    "state_group_str": 'a state-group string (for example "CONTIGUOUS_US")',
    "tax_unit_state": 'a two-letter string (for example "CA")',
    "vtd": 'a text code (for example "001")',
}


def _is_active_text_geography_variable(variable):
    return (
        variable is not None
        and variable.value_type is str
        and not variable.is_neutralized
        and not getattr(variable, "is_deleted", False)
    )


def validate_text_geography_input(variable_name, value):
    """Restore leading zeroes on numeric codes without changing supplied text."""
    expected_form = TEXT_GEOGRAPHY_INPUT_FORMS.get(variable_name)
    if expected_form is None:
        return value

    import h5py

    if isinstance(value, h5py.Dataset):
        # HDF5 marks variable-length strings on an object dtype. Both string
        # encodings can pass through to Core without reading the column here.
        if h5py.check_string_dtype(value.dtype) is not None:
            return value
        # Pass the materialized values to Core if they survive validation.
        value = value[()]
    width = GEOGRAPHY_CODE_WIDTHS.get(variable_name)
    error = f"{variable_name} must be supplied as {expected_form}."

    def code_limit(dtype):
        # Beyond the consecutive integers of this float type, a rounded
        # identifier can look integral even though its last digits were lost.
        limit = 10**width
        if dtype.kind == "f":
            limit = min(limit, 2 ** (np.finfo(dtype).nmant + 1))
        return limit

    # Keep the precision of typed columns and the individual types in
    # mixed Python sequences (e.g. ["2134", 2134, True]).
    array = np.asarray(value, dtype=None if hasattr(value, "dtype") else object)
    if array.dtype.kind in "SUT" or not array.size:
        return value
    if array.dtype.kind in "bc":
        raise ValueError(error)
    if array.dtype.kind in "iuf":
        if array.dtype.kind == "f":
            missing = np.isnan(array)
            has_missing = missing.any()
            codes = array[~missing] if has_missing else array
        else:
            has_missing = False
            codes = array
        if not codes.size:
            return value
        if width is None:
            raise ValueError(error)
        limit = code_limit(codes.dtype)
        exceeds_limit = (
            codes.dtype.kind == "f" or limit <= np.iinfo(codes.dtype).max
        ) and (codes >= limit).any()
        if (
            (codes < 0).any()
            or exceeds_limit
            or (codes.dtype.kind == "f" and (codes != np.trunc(codes)).any())
        ):
            raise ValueError(error)
        padded = np.char.zfill(codes.astype(np.int64, copy=False).astype(str), width)
        if has_missing:
            # Keep the original missing marker, including pandas.NA.
            result = np.array(value, dtype=object, copy=True)
            result[~missing] = padded
            return result
        return padded.item() if padded.ndim == 0 else padded

    # Core's situation holders and mixed columns use object arrays. Copy
    # only when a numeric entry needs replacing, never mutate caller data.
    result = None
    for index, item in enumerate(array.flat):
        if not isinstance(item, (numbers.Number, np.bool_)):
            continue
        if isinstance(item, (float, np.floating)) and np.isnan(item):
            continue
        numeric_item = int(item) if isinstance(item, np.integer) else item
        item_dtype = (
            np.asarray(item).dtype
            if isinstance(item, (float, np.floating))
            else np.dtype(np.int64)
        )
        if (
            width is None
            or isinstance(item, (bool, np.bool_))
            or not isinstance(numeric_item, (numbers.Real, Decimal))
            or (isinstance(numeric_item, Decimal) and not numeric_item.is_finite())
            or not 0 <= numeric_item < code_limit(item_dtype)
            or numeric_item != int(numeric_item)
        ):
            raise ValueError(error)
        if result is None:
            result = array.copy()
        result.flat[index] = str(int(item)).zfill(width)
    if result is None:
        return value
    return result.item() if result.ndim == 0 else result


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
        object.__setattr__(self, "_national_geographies", {})

    def snapshot(self, *, copy_receipts=False):
        snapshot = super().snapshot(copy_receipts=copy_receipts)
        if copy_receipts:
            # A new simulation re-reads its own inputs; only a clone, which
            # keeps this simulation's holders, inherits what they held.
            snapshot._untyped_counties.update(self._untyped_counties)
            snapshot._national_geographies.update(deepcopy(self._national_geographies))
        return snapshot

    def calculate_national_unit(self, *, year, adults, children, tenure):
        """Measure one unit nationally with this provider's forecast settings."""
        national = CountyRequiringSPMProvider(
            forecast=self.forecast,
            scenario=self.scenario,
            geography_kind="national",
            county_vintage=self.county_vintage,
            as_of=self.as_of,
        )
        result = national.calculate_unit(
            year=year, adults=adults, children=children, tenure=tenure
        )
        self.year_metadata(year)
        (geography,) = national.provenance()["geographies"]
        self._national_geographies[(year, tenure)] = geography
        return result

    def provenance(self):
        result = super().provenance()
        result["geographies"].extend(
            deepcopy(list(self._national_geographies.values()))
        )
        return result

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
                untyped[(year, str(value))] = repr(value)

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


@lru_cache(maxsize=1)
def _fips_by_county_name():
    from policyengine_us.tools.geography.county_helpers import county_str_by_fips

    return {name: code for code, name in county_str_by_fips().items()}


def _fill_entered_counties(unit, period, mask, counties):
    """Resolve only same-period inputs, never a calculated default county."""
    from policyengine_us.tools.general import has_input_for_period

    for variable in ("county", "county_str"):
        if not has_input_for_period(unit.simulation, variable, period):
            continue
        names = unit.household(variable, period)
        if variable == "county":
            names = names.decode_to_str()
        states = unit.household("state_code", period).decode_to_str()[mask]
        codes = _fips_by_county_name()
        for i, (name, state) in enumerate(zip(names[mask], states)):
            if counties[i] not in (None, "", b""):
                continue
            if isinstance(name, bytes):
                name = name.decode()
            if name in codes and name.endswith(f"_{state}"):
                counties[i] = codes[name]


def masked_policyengine_amount(unit, period, field, mask):
    """Return canonical float64 amounts for the units selected by ``mask``.

    The calculator's ``policyengine_amount`` evaluates every unit in the
    population, so a resource formula that only needs the SPM housing portion
    for units with housing assistance to cap would otherwise demand SPM
    geography and composition from units that never use them. Evaluate the
    selected units only. For household caps a blank code permits an entered
    county name or, failing that, national measurement. Datasets still need
    codes. Unselected units return 0.0 and record nothing.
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
        counties = np.asarray(unit.household("county_fips", period), dtype=object)[mask]
        if not unit.simulation.is_over_dataset and any(
            c in (None, "", b"") for c in counties
        ):
            _fill_entered_counties(unit, period, mask, counties)
    else:
        counties = [None] * len(adults)
    year = int(period.start.year)
    national = {}
    rows = []
    for a, k, t, c in zip(adults, children, tenures, counties):
        county = None if c is None else (c.decode() if isinstance(c, bytes) else str(c))
        key = (int(a), int(k), str(t).lower())
        if (
            bound.geography_kind == "county"
            and not county
            and not unit.simulation.is_over_dataset
        ):
            if key not in national:
                national[key] = bound.calculate_national_unit(
                    year=year, adults=key[0], children=key[1], tenure=key[2]
                )[field]
            rows.append(national[key])
        else:
            rows.append(bound._amounts(year, *key, county)[index])
    result[mask] = rows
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


def watch_modifier(modifier):
    """Wrap a ``modify_parameters`` modifier so the caller can see the tree
    core hands it. Returns the modifier to pass to core and the list that
    gets that tree, or ``modifier`` and None for a reform dictionary, which
    core applies to the system's own tree."""
    if not callable(modifier):
        return modifier, None
    handed = []

    @wraps(modifier)
    def watched(tree):
        handed.append(tree)
        return modifier(tree)

    return watched, handed


# The tree each system last put in place itself: a copy-on-write clone
# (``detach_parameters``), or core's deep copy of a baseline tree
# (``own_installed_tree``). Kept here rather than on the system, so a
# copy or a pickle of a system does not inherit it.
_OWN_TREES = weakref.WeakKeyDictionary()


def record_own_tree(system, tree) -> None:
    """Note that ``system`` put ``tree`` in place itself, so nothing else
    reads it."""
    try:
        _OWN_TREES[system] = weakref.ref(tree)
    except TypeError:
        pass


def holds_own_tree(system, tree) -> bool:
    """Whether ``tree`` is the tree ``system`` last put in place itself, and
    no branch has adopted it since (adoption marks it shared)."""
    try:
        ref = _OWN_TREES.get(system)
    except TypeError:
        return False
    return ref is not None and ref() is tree and not tree_is_shared(tree)


class ForeignParameterTreeError(ValueError):
    """A reform left in place a parameter tree its system did not put there:
    its ``apply`` assigned ``parameters``, or a ``modify_parameters`` modifier
    returned a tree other than the one it was handed.

    Such a tree may be another system's, so nothing rebuilds its derived
    series; the reform's own writes have already reached it. On a built
    system, a reform or ``modify_parameters`` modifier that left such a tree
    in place and then failed for its own reason raises this error, with its
    own error as the cause (``refuse_tree_after_failure``); so does a reform
    applied to a simulation whose policy's series were never built (one core
    built, ``PerCapitaReformMixin.apply_reform``). While a system is
    being built with a reform (``CountryTaxBenefitSystem(reform=...)``,
    ``derive_reform_system``), the reform's own error is raised instead, and
    no system is returned.
    """

    def __init__(self):
        super().__init__(
            "A reform put in place a parameter tree this system did not build: "
            "its `apply` assigned `parameters`, or its `modify_parameters` "
            "modifier returned a tree other than the one it was handed. That "
            "tree may be another system's, so PolicyEngine refuses it rather "
            "than rebuild its derived per-capita series. Change values on "
            "`self.parameters` in place, or change the tree the modifier is "
            "handed and return that same tree. The reform's own writes reached "
            "the tree it put in place; discard this system or simulation."
        )

    def __reduce__(self):
        # Rebuild without ``__init__``, which takes no argument, from the
        # ``args`` and attributes the error holds now, so pickle and ``copy``
        # keep its message and notes even after ``args`` was reassigned.
        return copyreg.__newobj__, (type(self), *self.args), self.__dict__


def refuse_unowned_tree(system, tree_before) -> None:
    """Raise ``ForeignParameterTreeError`` if a reform left in place of
    ``tree_before`` a tree ``system`` did not put in place itself.

    A reform's ``apply`` can assign ``parameters``, and so install a tree
    other systems read: the module ``system``'s tree, another simulation's, or
    one a simulation lends its branches. Every rebuild of the derived series
    after the reform would then write to that tree. So right after a reform
    applies, and before any series is rebuilt, the tree is accepted only if it
    is ``tree_before`` or the tree this system last put in place itself
    (``holds_own_tree``: a copy-on-write clone, or core's copy of a baseline
    tree that ``modify_parameters`` kept). Anything else is refused, marked
    shared or not, as a tree a modifier returns is (``own_installed_tree``).
    One case passes: where the copy-on-write barrier is armed
    (``Simulation.apply_reform``, a branch, a core ``Reform`` instance's
    ``apply_reform_set``), a reform that assigns a tree marked shared and then
    reads ``self.parameters`` gets a copy-on-write clone of it, as for any
    shared tree, so it holds its own copy and the assigned tree gets nothing
    written after that read. The barrier takes one copy per application:
    ``detach_parameters`` disarms it whenever it copies a shared tree, as on
    a reform's first read of one or in a ``modify_parameters`` call. So once
    a reform has taken that copy, a marked tree it then assigns is read
    through ``self.parameters`` as it is and takes the reform's later
    writes. It is refused here unless a later call in the reform copies it
    first: ``modify_parameters``, ``load_extension`` and
    ``add_abolition_parameters`` copy a marked tree whether or not the
    barrier is armed, and a nested ``apply_reform_set`` arms it again, so
    its reform's first read does. That copy is recorded as the system's own
    and passes, and the assigned tree keeps any write made before it.

    One marked tree is accepted after that copy although nothing copies it:
    ``tree_before`` itself. A reform that reads ``self.parameters``, which
    takes the copy, and then puts back the shared tree it started with holds
    that tree again, so it passes here by identity. Its writes through
    ``self.parameters`` after that reach that tree, and every system that
    reads it (the module ``system``, a lender, a parent), unless a later
    call copies it first, as above. Nothing compares or rebuilds its series
    (``_written_series``, ``refresh_per_capita_series_after_reform``), and
    nothing empties the lender's cached views of it, after a failure either
    (``_drop_parameter_views``). The copy-on-write barrier has always
    allowed this sequence; it is a known limit, not detected here.

    The refused system keeps the assigned tree (nothing is rolled back). Its
    cache of parameter views is its own: setting ``parameters`` to another
    tree gives a system an empty cache (the ``parameters`` setter), so a
    simulation or branch that borrowed a tree caches no view of the assigned
    one in its lender's cache, and the failure steps of
    ``apply_refusing_series_writes`` empty it again
    (``_drop_parameter_views``). Used further, the refused system would
    calculate on that tree and rebuild series in it after a later reform,
    so it must be discarded: a refused branch stays in its
    parent's ``branches`` under its name, and a traced parent's later
    tracing walk (``SPMSimulationMixin._isolate_parameter_tracing``) still
    primes it, writing its tracer onto the root of the tree it holds.
    """
    if isinstance(system, SharedParameterPolicy):
        tree = system.__dict__.get("shared_parameters")
    else:
        tree = getattr(system, "parameters", None)
    if tree is None or tree is tree_before or holds_own_tree(system, tree):
        return
    raise ForeignParameterTreeError()


def refuse_tree_after_failure(error, check, *args) -> None:
    """Run ``check(*args)`` after a reform or ``modify_parameters`` modifier
    failed with ``error``, and raise the refusal it raises, if any, with
    ``error`` as its cause.

    A reform that put a tree in place itself (assigning ``parameters``, also
    from a modifier's closure) and then failed never reached the check that
    follows a reform that returns. Its system keeps that tree, and the next
    reform would take it as the system's own and rebuild series in it. So
    ``check`` (``refuse_unowned_tree``, or the rebuild after a failed reform,
    which calls it first) refuses that tree, and the caller learns to discard
    the system. An existing ``ForeignParameterTreeError`` goes back to the
    caller unchanged without running ``check``, which could replace the
    refusal if the ownership lookup hashes a custom policy whose hash now
    fails. When ``check`` passes, the caller re-raises ``error`` unchanged
    too. Any other error ``check`` raises, such as the rebuild's own
    ``ValueError`` on a tree it cannot rebuild, propagates in place of
    ``error``, with ``error`` as its ``__context__``.

    On a core ``Reform`` instance's system, ``modify_parameters`` checks a
    failed modifier with ``refuse_unowned_tree``, not ``own_installed_tree``.
    So a modifier that assigned the copy core handed it, through a closure,
    and then raised is refused for that copy, though a modifier that returns
    the copy has it adopted as the system's own.
    """
    if isinstance(error, ForeignParameterTreeError):
        return
    try:
        check(*args)
    except ForeignParameterTreeError as foreign:
        raise foreign from error


def own_installed_tree(system, tree_before, handed=None) -> None:
    """Refuse the tree a ``modify_parameters`` call put in place of
    ``tree_before``, unless it is a tree ``system`` can hold as its own.

    Core installs whatever tree a ``modify_parameters`` modifier returns,
    which can be a tree other systems read: the module ``system``'s tree,
    another simulation's, or one a simulation lends its branches. The
    reform's later writes and every rebuild of the derived series would then
    reach that tree. So the tree is kept only if it is ``tree_before``, the
    tree this system last put in place itself (``holds_own_tree``), or, with
    ``handed`` (``watch_modifier``), the tree core handed the modifier: core's
    ``Reform.modify_parameters`` makes that one as a deep copy of its
    baseline's tree, which has one reader though it carries the baseline's
    shared mark, which is dropped. Any other tree, marked shared or not,
    raises ``ForeignParameterTreeError`` before any series is rebuilt on it,
    as a tree a reform assigns itself does (``refuse_unowned_tree``). That
    includes a fresh clone of the tree the modifier was handed: change the
    handed tree and return it. Core has already put the refused tree in
    place, and nothing is rolled back, so the system must be discarded.
    """
    shared_policy = isinstance(system, SharedParameterPolicy)
    if shared_policy:
        tree = system.__dict__.get("shared_parameters")
    else:
        tree = getattr(system, "parameters", None)
    if tree is None or tree is tree_before or holds_own_tree(system, tree):
        return
    if handed is not None and any(tree is given for given in handed):
        unmark_tree_shared(tree)
        record_own_tree(system, tree)
        return
    raise ForeignParameterTreeError()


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
    variable-only reforms (such as active structural reforms) only rebind
    variables, so they never read ``parameters`` and never pay for a clone.
    """

    shared_policy_base = None

    @property
    def parameters(self):
        if self.__dict__.get("detaching_shared_parameters", False):
            self.detach_parameters()
        return self.__dict__["shared_parameters"]

    @parameters.setter
    def parameters(self, value):
        replaced = value is not self.__dict__.get("shared_parameters")
        self.__dict__["shared_parameters"] = value
        if replaced:
            # A system that borrows a tree also borrows its lender's cache of
            # parameter views (``share_spm_policy``, a branch), and core
            # caches each view it reads in the cache the system holds. So
            # another tree starts an empty cache of this system's own, and
            # views of it never reach the lender's. The callers that set the
            # cache themselves (core's ``modify_parameters``,
            # ``isolate_parameter_tracing``, ``_adopt_detached_parameters``)
            # still do so right after.
            self._parameters_at_instant_cache = {}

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
        private = unmark_tree_shared(tree.clone())
        self.__dict__["shared_parameters"] = private
        record_own_tree(self, private)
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
        if getattr(type(self), "owns_installed_tree", False):
            # A policyengine-us system refuses a tree a reform assigns itself
            # in its own ``apply_reform_set``.
            with self.detaching_parameters():
                return super().apply_reform_set(reform)
        # A core ``Reform`` instance's ``apply_reform_set`` is core's, which
        # checks nothing, so refuse here a tree the reform assigned itself,
        # before anything rebuilds a series on it. Core applies each member
        # of a tuple through this method again, so each member is checked.
        tree = self.__dict__.get("shared_parameters")
        try:
            with self.detaching_parameters():
                result = super().apply_reform_set(reform)
        except Exception as error:
            # A reform that put a tree in place and then failed for its own
            # reason is refused for that tree too, with its own error as the
            # cause, so the caller learns to discard this system. A refusal
            # already raised (a member's, say) goes on unchanged, with its own
            # cause, and nothing is looked up for it.
            refuse_tree_after_failure(error, refuse_unowned_tree, self, tree)
            raise
        refuse_unowned_tree(self, tree)
        return result

    def modify_parameters(self, modifier_function):
        # The documented way for a reform to edit parameters, and core hands
        # the live tree to the modifier rather than a copy.
        self.detach_parameters()
        if getattr(type(self), "owns_installed_tree", False):
            # A policyengine-us system refuses a tree a modifier returns
            # itself, before it rebuilds the series on it. Read the class: a
            # core ``Reform`` instance answers an attribute it lacks from its
            # baseline, a policyengine-us system.
            return super().modify_parameters(modifier_function)
        tree = self.__dict__["shared_parameters"]
        watched, handed = watch_modifier(modifier_function)
        try:
            result = super().modify_parameters(watched)
        except Exception as error:
            # Core installs no tree when the modifier raises, but the
            # modifier can have assigned this system's ``parameters`` through
            # a closure first: refuse that tree as ``apply_reform_set`` does,
            # even the copy core handed it (``refuse_tree_after_failure``).
            refuse_tree_after_failure(error, refuse_unowned_tree, self, tree)
            raise
        own_installed_tree(self, tree, handed)
        return result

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


def parameters_without_detaching(system):
    """The tree ``system`` reads, without tripping the copy-on-write barrier.

    For reads only: a write must go through ``parameters``, so that a shared
    tree is cloned first.
    """
    if isinstance(system, SharedParameterPolicy):
        return system.__dict__.get("shared_parameters")
    return getattr(system, "parameters", None)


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


class _TracedParameterCache(dict):
    """A traced system's dated parameter views, emptied after a shared update.

    ``Parameter.update`` clears the at-instant caches on the updated leaf's
    ``parent`` chain. A traced simulation's shallow copy of a shared root is
    not on that chain, because the shared children still name the original
    root as their parent, and core never clears a system's own cache of
    views. Every update does raise ``_change_count`` on the nodes at the top
    of that chain, which ``change_counting_nodes`` finds. So this cache keeps
    those nodes' counts from when tracing started and empties itself on the
    first lookup after one has moved. Core looks a view up with ``in`` on a
    node's cache and with ``get`` on a system's.
    """

    def __init__(self, nodes, counts=None, views=()):
        super().__init__(views)
        self._nodes = tuple(nodes)
        self._counts = (
            [node._change_count for node in self._nodes]
            if counts is None
            else list(counts)
        )

    def _refresh(self):
        counts = [node._change_count for node in self._nodes]
        if counts != self._counts:
            self.clear()
            self._counts = counts

    def __contains__(self, instant):
        self._refresh()
        return super().__contains__(instant)

    def get(self, instant, default=None):
        self._refresh()
        return super().get(instant, default)

    def __reduce_ex__(self, protocol):
        # Take the views in one step, as core's own cache does, rather than
        # walk the dictionary while another thread adds to it.
        return (type(self), (self._nodes, self._counts, dict.copy(self)))

    def __deepcopy__(self, memo):
        # Record the copy before its contents, as core's own cache does, so a
        # view that leads back to this cache finds the copy.
        copied = type(self)(())
        memo[id(self)] = copied
        copied._nodes = deepcopy(self._nodes, memo)
        copied._counts = list(self._counts)
        for instant, view in dict.copy(self).items():
            copied[deepcopy(instant, memo)] = deepcopy(view, memo)
        return copied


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
    Core clears neither that copy's cache nor the system's cache of views
    when a shared leaf is updated in place, so both are
    ``_TracedParameterCache`` objects, which empty themselves after one.

    Prime the copy as traced rather than waiting for core to mark it. Core sets
    those fields in ``_run_formula``, but ``_calculate`` reads
    ``parameters(period).gov.abolitions`` first, so the at-instant node for
    each period is built and cached before the tree is ever marked as traced
    and no parameter access is recorded at all.
    """
    root = system.parameters
    if root is None:
        return None
    nodes = change_counting_nodes(root)
    if tree_is_shared(root):
        # The copy shares the original's children, whose ``parent`` is still
        # the original root, so an update through either root clears the
        # original's cache and not the copy's: the copy's cache checks the
        # counts instead. Mark the copy shared, so a reform takes a clone
        # before it writes.
        root = mark_tree_shared(copy(root))
        root._at_instant_cache = _TracedParameterCache(nodes)
        system.parameters = root
    else:
        # Nobody else reads this tree, so it can be marked traced where it
        # stands - and leaving it in place keeps each parameter's parent
        # pointing at the root whose at-instant cache an edit has to clear.
        root._at_instant_cache = {}
    system._parameters_at_instant_cache = _TracedParameterCache(nodes)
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
    """Clone policy state, with every variable on the clone's own entities.

    Core's ``TaxBenefitSystem.clone`` copies the entities, but its variable
    copies still point at the original system's entities, and it copies
    ``entities``, ``person_entity`` and ``group_entities`` separately. Let
    core clone the parameters and entities, keep one entity object per key,
    then deep-copy the variables onto those entities.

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


def _built_for_another_policy(variable, population, holder):
    """Whether ``variable`` cannot use ``holder``, which sits in ``population``:
    the holder is in another entity's population, or has storage for (or not
    for) an ``ETERNITY`` variable."""
    return variable is not None and (
        variable.entity.key != population.entity.key
        or (variable.definition_period == periods_.ETERNITY)
        != holder._memory_storage.is_eternal
    )


class SPMSimulationMixin:
    """Keep forecast selection and receipts private to each simulation."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Core applies the reform set to the system after building the
        # populations, and does not bind them to the result.
        self._rebind_holders()
        # Core's situation builder writes holders directly on this simulation.
        # Dataset inputs already pass through set_input during loading.
        if not getattr(self, "is_over_dataset", False):
            registered = self.tax_benefit_system.variables
            for variable_name in (
                TEXT_GEOGRAPHY_INPUT_FORMS.keys() & self.input_variables
            ):
                variable = registered.get(variable_name)
                if not _is_active_text_geography_variable(variable):
                    continue
                holder = self.get_holder(variable_name)
                for known_period in dict.fromkeys(holder.get_known_periods()):
                    if (
                        variable.end is not None
                        and known_period.start.date > variable.end
                    ):
                        continue
                    array = holder.get_array(known_period, self.branch_name)
                    if array is not None:
                        repaired = validate_text_geography_input(variable_name, array)
                        if repaired is not array:
                            holder.set_input(known_period, repaired, self.branch_name)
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
        """Bind this simulation and its branches to their own systems.

        A simulation's populations and holders can belong to another system
        than the one it ends up with: construction builds them before core
        applies the reform set to the system, ``clone`` copies the system,
        and the baseline ``system.py`` rebuilds and the behavioural-response
        measurement branch are branches given the baseline's system. Core's
        ``_bind_to_tax_benefit_system`` binds them, as it binds the baselines
        core builds: it drops holders for variables the system lacks or
        defines for another entity or the other kind of ``ETERNITY`` storage,
        with their input records. Core does not name the simulation on its
        system, which ``_isolate_parameter_tracing`` reads, so that is done
        here.

        To be removed later: once this package stops giving existing
        simulations another system (core does not yet offer a way to share
        one system between simulations whose policies differ) and stops
        copying the parameter tree's top node for each traced simulation,
        nothing needs this, and core's private method is not called from
        here.
        """
        self._bind_to_tax_benefit_system()
        self._claim_tax_benefit_systems()

    def _claim_tax_benefit_systems(self):
        """Name this simulation, and each of its branches, on its own system."""
        self.tax_benefit_system.simulation = self
        for branch in self.branches.values():
            branch._claim_tax_benefit_systems()

    def _refuse_inputs_baseline_policy_drops(self):
        """Raise, naming each variable, if this baseline arm drops an input.

        The arm drops each holder built for the reform's definition of a
        variable that baseline policy's definition cannot use, with its
        inputs, and calculates the variable
        (``_bind_to_tax_benefit_system``). Where the caller gave
        that variable an input, the arm, and the S0 the dataset rule reads
        from it, would rest on a value the caller never gave, so refuse it.

        This reads the arm's own holders and core's record of the arm's
        inputs, ``_user_input_keys``, and matches a recorded input by
        variable name alone: the keys the arm copied from the reform keep the
        reform's branch name. Only the country simulations' rebuild of the arm
        (``system._rebuild_baseline_branch``), at the end of construction,
        hands this an arm that still holds such a holder with its keys. Where
        core builds the arm, in construction and in ``subsample``, its
        ``_bind_to_tax_benefit_system`` has already dropped both, so an input
        set after construction and then subsampled is dropped and calculated,
        as on main.
        """
        variables = self.tax_benefit_system.variables
        recorded = {key[0] for key in getattr(self, "_user_input_keys", ())}
        names = sorted(
            name
            for population in self.populations.values()
            for name, holder in population._holders.items()
            if name in recorded
            and _built_for_another_policy(variables.get(name), population, holder)
        )
        if names:
            raise ValueError(
                f"Baseline policy cannot hold the input given for {', '.join(names)}: "
                "the reform defines it in another entity or with other ETERNITY "
                "storage than baseline policy, so the reform's baseline arm would "
                "calculate it in place of the input."
            )

    def apply_reform(self, reform):
        policy = self.tax_benefit_system
        detaching = getattr(policy, "detaching_parameters", None)
        if detaching is None or policy.detaching_shared_parameters:
            # Either an ordinary system, or core recursing through a tuple of
            # reforms into this override again. Reading ``parameters`` inside
            # the armed window would itself trip the barrier and clone the
            # tree, which is exactly what a variable-only reform must not pay.
            # Core's ``apply_reform`` binds this simulation and its branches.
            super().apply_reform(reform)
            self._claim_tax_benefit_systems()
            return
        previous_children = getattr(policy.parameters, "children", None)
        with detaching():
            super().apply_reform(reform)
        self._adopt_detached_parameters(previous_children)
        # A detached tree is a fresh root, carrying none of the trace state
        # core wrote onto the one it replaced.
        self._isolate_parameter_tracing()
        self._claim_tax_benefit_systems()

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

    def subsample(
        self, n=None, frac=None, seed=None, time_period=None, quantize_weights=True
    ):
        baseline = getattr(self, "baseline", None)
        if is_attached_baseline_arm(self):
            raise ValueError(
                "Cannot subsample an attached baseline arm separately. "
                "Subsample the reform simulation to keep the populations aligned."
            )
        if self.branch_name == "baseline" and baseline is not None:
            raise ValueError(
                'A simulation named "baseline" with a baseline arm cannot '
                "subsample. Name the branch something else, such as "
                'get_branch("trial"), and subsample that.'
            )
        options = dict(
            n=n,
            frac=frac,
            seed=seed,
            time_period=time_period,
            quantize_weights=quantize_weights,
        )
        original = vars(self).copy()
        system = self.tax_benefit_system
        data_modified = system.data_modified
        forecast = system.spm_forecast_provider
        baseline_policy = None
        # Core replaces populations before loading the sampled inputs. Keep
        # the original state and county records until both arms have rebuilt.
        self._fast_cache = self._fast_cache.copy()
        self.branches = {}
        try:
            system.spm_forecast_provider = forecast.snapshot(copy_receipts=True)
            if baseline is not None:
                if seed is None:
                    options["seed"] = self.dataset.name
                if time_period is None:
                    options["time_period"] = self.default_calculation_period
                weight_period = self._subsample_weight_period(options["time_period"])
                weights = self.calculate(
                    "household_weight", weight_period, map_to="person"
                )
            result = super().subsample(**options)
            if baseline is not None:
                sampled = baseline.clone(clone_tax_benefit_system=False)
                if getattr(sampled, "dataset", None) is None:
                    sampled.dataset = original["dataset"]
                calculate = sampled.calculate

                def calculate_with_sampling_weights(variable, period=None, **kwargs):
                    # Core uses these weights to choose households. It still
                    # rescales the baseline's own inputs on the chosen sample.
                    if (
                        variable == "household_weight"
                        and kwargs.get("map_to") == "person"
                    ):
                        return weights
                    return calculate(variable, period, **kwargs)

                # The baseline can lack weights when they were supplied only
                # to the reform. It uses the reform's selection period too.
                sampled._subsample_weight_period = lambda _: weight_period
                sampled.calculate = calculate_with_sampling_weights
                try:
                    super(SPMSimulationMixin, sampled).subsample(**options)
                finally:
                    del sampled.calculate
                    del sampled._subsample_weight_period
                if not all(
                    np.array_equal(population.ids, sampled.populations[key].ids)
                    and (
                        population.entity.is_person
                        or np.array_equal(
                            population.members_entity_id,
                            sampled.populations[key].members_entity_id,
                        )
                    )
                    for key, population in self.populations.items()
                ):
                    raise ValueError(
                        "The reform and baseline samples have different populations."
                    )
                sampled.parent_branch = self
                sampled.trace = self.trace
                sampled.tracer = self.tracer
                self.branches["baseline"] = self.baseline = sampled
            self._record_county_input_types()
            if baseline is not None:
                # An owning simulation keeps the same baseline policy across
                # samples. An inherited arm stays owned by its original parent.
                if original["branches"].get("baseline") is baseline:
                    baseline_policy = baseline.tax_benefit_system
                    baseline_policy_state = vars(baseline_policy).copy()
                    baseline_policy.spm_forecast_provider = (
                        sampled.tax_benefit_system.spm_forecast_provider
                    )
                    sampled.tax_benefit_system = baseline_policy
                    sampled._rebind_holders()
                sampled._isolate_parameter_tracing()
                if baseline_policy is not None:
                    vars(baseline).pop(BEHAVIORAL_RESPONSE_CACHE_ATTR, None)
        except BaseException:
            vars(self).clear()
            vars(self).update(original)
            system.data_modified = data_modified
            system.spm_forecast_provider = forecast
            if baseline_policy is not None:
                vars(baseline_policy).clear()
                vars(baseline_policy).update(baseline_policy_state)
            raise
        return result

    def set_input(self, variable_name, period, value):
        # Core's loader calls set_input for every dataset format. Reject saved
        # measurement/resource outputs here without loading the population twice.
        # Household situation overrides remain available for model unit tests;
        # public consumers validate their household input contract separately.
        if variable_name in TEXT_GEOGRAPHY_INPUT_FORMS:
            refuse_on_read_only(self, "set_input")
            variable = self.tax_benefit_system.variables.get(variable_name)
            if _is_active_text_geography_variable(variable) and (
                variable.end is None
                or periods_.period(period).start.date <= variable.end
            ):
                value = validate_text_geography_input(variable_name, value)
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
