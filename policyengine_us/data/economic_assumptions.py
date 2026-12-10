import pandas as pd
import yaml

from policyengine_us.data.dataset_schema import (
    US_ENTITIES,
    USSingleYearDataset,
    USMultiYearDataset,
)
from policyengine_us.tools.per_capita_uprating import (
    DERIVED_FROM,
    PER_CAPITA_SUFFIX,
    check_per_capita_series_is_current,
    is_national_total_path,
    per_capita_path,
)

# The default end year for dataset extension is derived at runtime from
# the shipped CPI-U parameter YAML (gov.bls.cpi.cpi_u).  When the CPI-U YAML
# is updated with new projection years, datasets will automatically
# extend to match — no hardcoded year constant to maintain.
CPI_U_PARAM_PATH = "gov.bls.cpi.cpi_u"
# Storage continues at most this many years past the requested end year to
# reach the end of a zero in an uprating index (see ``_storage_plan``).
_MAX_YEARS_PAST_END = 10
DEFAULT_MICRODATA_UPRATING = (
    "calibration.gov.cbo.income_by_source.adjusted_gross_income"
)

# These controls describe a decision for one supplied payment year, rather
# than a characteristic to project. Legacy COLA-withheld booleans retain
# their existing carry-forward behavior.
_EXACT_YEAR_COLA_OVERRIDES = (
    "social_security_retirement_cola_override",
    "social_security_disability_cola_override",
    "social_security_survivors_cola_override",
    "social_security_dependents_cola_override",
    "ss_calculator_cola_override",
)

# Exact-year derived population aggregates depend on a single year's baseline
# enrollment and weighting, so generated future years drop them to force
# recomputation rather than silently carrying base-year values forward.
_EXACT_YEAR_DERIVED_COLUMNS = ("medicaid_slcsp_relative_cost_index",)

# Entity identifiers and memberships. A year added past the one asked for
# keeps those that are inputs (``_storage_plan``).
_IDENTIFIERS = tuple(f"{entity}_id" for entity in US_ENTITIES) + tuple(
    f"person_{group}_id" for group in US_ENTITIES if group != "person"
)

MICRODATA_UPRATING_OVERRIDES = {
    "american_opportunity_credit": DEFAULT_MICRODATA_UPRATING,
    "cdcc_relevant_expenses": DEFAULT_MICRODATA_UPRATING,
    "employment_income": "calibration.gov.irs.soi.employment_income",
    "employment_income_last_year": "calibration.gov.irs.soi.employment_income",
    "energy_efficient_home_improvement_credit": DEFAULT_MICRODATA_UPRATING,
    "foreign_earned_income_exclusion": DEFAULT_MICRODATA_UPRATING,
    "foreign_tax_credit": DEFAULT_MICRODATA_UPRATING,
    "interest_deduction": DEFAULT_MICRODATA_UPRATING,
    "long_term_capital_gains": "calibration.gov.irs.soi.long_term_capital_gains",
    "misc_deduction": DEFAULT_MICRODATA_UPRATING,
    "partnership_income": "calibration.gov.irs.soi.partnership_s_corp_income",
    "partnership_s_corp_income": "calibration.gov.irs.soi.partnership_s_corp_income",
    "partnership_self_employment_net_earnings": "calibration.gov.irs.soi.self_employment_income",
    "person_weight": "calibration.gov.census.populations.total",
    "pre_tax_contributions": DEFAULT_MICRODATA_UPRATING,
    "rent": "gov.bls.cpi.cpi_u_less_food_and_energy",
    "savers_credit": DEFAULT_MICRODATA_UPRATING,
    "self_employment_income": "calibration.gov.irs.soi.self_employment_income",
    "self_employed_health_insurance_ald": DEFAULT_MICRODATA_UPRATING,
    "self_employed_pension_contribution_ald": DEFAULT_MICRODATA_UPRATING,
    "social_security": "calibration.gov.irs.soi.social_security",
    # Dataset extension precedes constructor migration to the reported twins.
    # Resolve these national totals through the existing per-capita uprater.
    "social_security_retirement": "calibration.gov.irs.soi.social_security",
    "social_security_disability": "calibration.gov.irs.soi.social_security",
    "social_security_survivors": "calibration.gov.irs.soi.social_security",
    "social_security_dependents": "calibration.gov.irs.soi.social_security",
    "s_corp_income": "calibration.gov.irs.soi.partnership_s_corp_income",
    "spm_unit_weight": "calibration.gov.census.populations.total",
    "state_and_local_sales_or_income_tax": DEFAULT_MICRODATA_UPRATING,
    "sstb_self_employment_income": "calibration.gov.irs.soi.self_employment_income",
    "taxable_pension_income": "calibration.gov.irs.soi.taxable_pension_income",
    "taxable_unemployment_compensation": DEFAULT_MICRODATA_UPRATING,
    "tax_unit_weight": "calibration.gov.census.populations.total",
    "tax_exempt_pension_income": DEFAULT_MICRODATA_UPRATING,
    "total_self_employment_income": "calibration.gov.irs.soi.self_employment_income",
}


def get_parameter_last_year(parameter) -> int:
    """Return the latest year explicitly defined in a parameter's YAML file.

    Reads the YAML source file (via ``parameter.file_path``), parses
    the ``values`` mapping, sorts its date keys chronologically, and
    returns the year component of the latest entry.

    This deliberately reads the YAML on disk rather than the runtime
    ``values_list``, because ``uprating_extensions.py`` programmatically
    extends many parameters to 2100 after loading — and we want the
    last *authored* year, not the extrapolated one.
    """
    with open(parameter.file_path) as f:
        data = yaml.safe_load(f)
    date_keys = sorted(str(k) for k in data.get("values", {}).keys())
    return int(date_keys[-1][:4])


def _get_default_end_year(system=None) -> int:
    """Derive the default end year from the shipped CPI-U parameter's YAML.

    The horizon is the last year the shipped ``gov.bls.cpi.cpi_u`` file
    covers, whatever CPI-U node ``system`` holds, so ``system`` is not read.
    A reform can replace that node with an in-memory ``Parameter``, which
    has no file, with one read from another YAML file, or remove it; none
    of these moves the horizon. The system's own CPI-U values still drive
    growth.
    """
    from policyengine_us.system import system as default_system

    return get_parameter_last_year(
        _resolve_parameter(default_system.parameters, CPI_U_PARAM_PATH)
    )


def extend_single_year_dataset(
    dataset: USSingleYearDataset,
    end_year: int | None = None,
    system=None,
) -> USMultiYearDataset:
    """Extend a single-year US dataset to multiple years via uprating.

    Builds a frame set for each year from the base year through
    ``end_year`` using shallow dataset copies, then applies multiplicative
    uprating using growth factors derived from the policyengine-us parameter
    tree.

    If ``end_year`` is not provided, it defaults to the latest year
    covered by the shipped CPI-U parameter file (gov.bls.cpi.cpi_u). Years
    past ``end_year`` are stored when an uprating index is zero in
    ``end_year`` and nonzero later, and they hold only the columns that age
    on such an index and that core reads as data (``_storage_plan``).

    Variables without an uprating parameter are carried forward unchanged,
    except the four component COLA overrides and ``ss_calculator_cola_override``
    (which become automatic ``-1`` in generated rows; the supplied base year
    and legacy COLA-withheld booleans are preserved) and exact-year derived
    population-aggregate columns such as ``medicaid_slcsp_relative_cost_index``
    (which are dropped in generated years so they are recomputed rather than
    carried forward stale).
    """
    if system is None:
        from policyengine_us.system import system as _system

        system = _system

    if end_year is None:
        end_year = _get_default_end_year()

    start_year = int(dataset.time_period)
    if end_year < start_year:
        raise ValueError(
            f"end_year ({end_year}) must be >= dataset base year ({start_year})."
        )
    last_year, recovering = _storage_plan(dataset, end_year, system)
    # Copy the base year too, so the returned multi-year dataset never
    # holds the caller's DataFrames directly. ``deep=False`` shares
    # base-year buffers under pandas copy-on-write; uprating's whole-column
    # assignments then materialize only the columns they replace.
    datasets = [dataset.copy(deep=False)]
    for year in range(start_year + 1, last_year + 1):
        if year > end_year:
            # A year past ``end_year`` stores only the columns
            # ``_storage_plan`` names. Core computes every other variable
            # there as it would if storage ended at ``end_year``: a formula
            # variable by its formula, an input from its latest stored year.
            next_year = _only_columns(dataset, recovering)
        else:
            next_year = dataset.copy(deep=False)
        next_year.time_period = str(year)
        for name in _EXACT_YEAR_COLA_OVERRIDES:
            if name in next_year.person:
                next_year.person[name] = -1
        for name in _EXACT_YEAR_DERIVED_COLUMNS:
            if name in next_year.person:
                del next_year.person[name]
        datasets.append(next_year)

    multi_year_dataset = USMultiYearDataset(datasets=datasets)
    # Every year above is a private copy; no defensive copy needed.
    return _apply_uprating(multi_year_dataset, system=system, copy=False)


def _apply_uprating(
    dataset: USMultiYearDataset, system=None, copy: bool = True
) -> USMultiYearDataset:
    """Apply year-over-year uprating to all years in a multi-year dataset.

    With ``copy=False`` the input dataset is modified in place; callers
    passing datasets they own privately (like ``extend_single_year_dataset``)
    use this to skip a full defensive copy.
    """
    if system is None:
        from policyengine_us.system import system as _system

        system = _system

    if copy:
        dataset = dataset.copy()

    years = sorted(dataset.datasets.keys())
    for index, year in enumerate(years):
        if index == 0:
            continue
        current = dataset.datasets[year]
        previous = dataset.datasets[year - 1]
        _apply_single_year_uprating(
            current,
            previous,
            system,
            history=[dataset.datasets[earlier] for earlier in years[:index]],
        )

    return dataset


def _apply_single_year_uprating(current, previous, system, history=None):
    """Apply multiplicative uprating from previous year to current year.

    For each variable column in each entity DataFrame, looks up its
    dataset-extension uprating parameter path. Formula and adds/subtracts
    variables cannot use Core variable-level uprating, so their dataset-only
    upraters live in ``MICRODATA_UPRATING_OVERRIDES`` instead.

    Variables without an uprating parameter are left unchanged and carry the
    base-year values forward. No growth is defined from a zero index: while
    the index stays at zero the previous year's values carry, so a series a
    reform zeroes keeps its columns at zero. When the index is nonzero
    again, the column grows from the latest earlier year at which the index
    was nonzero, as core uprates a stored input from that input's own year.
    If the index has been zero since the earliest year in ``history``, the
    previous year's values carry. ``history`` lists the aged frames up to
    and including ``previous``, oldest first; ``_apply_uprating`` passes
    every earlier year. It defaults to ``previous`` alone, so a caller that
    chains years itself must pass it for a zero to recover. Core ages the
    years after the stored ones, so ``extend_single_year_dataset`` stores
    the columns on an index whose zero reaches its last year through the
    end of that zero (``_storage_plan``). Only the columns ``current``
    holds are aged.
    """
    history = (previous,) if history is None else history
    current_year = int(current.time_period)
    previous_year = int(previous.time_period)
    current_period = f"{current_year}-01-01"
    previous_period = f"{previous_year}-01-01"

    for table_name, current_df, prev_df in zip(
        current.table_names, current.tables, previous.tables
    ):
        for col in current_df.columns:
            param = _uprating_parameter(col, system)
            if param is None:
                continue

            derived_from = getattr(param, "metadata", {}).get(DERIVED_FROM)
            if derived_from:
                for period in (previous_period, current_period):
                    check_per_capita_series_is_current(
                        system.parameters, derived_from, period
                    )
            prev_val = param(previous_period)
            curr_val = param(current_period)
            if prev_val is None or curr_val is None:
                # An undefined uprating series (a reform can end one with
                # None) has no growth to apply. Carrying the column forward
                # would quietly freeze it, so refuse instead.
                raise ValueError(
                    f"Cannot age {col} from {previous_year} to {current_year}: "
                    f"its uprating parameter {param.name} is undefined at "
                    f"{previous_period if prev_val is None else current_period}."
                )
            if prev_val == 0:
                # No growth is defined from zero. The frame still holds the
                # base year's values, which a reform that zeroed the series
                # ended, so carry the previous year's while the zero lasts,
                # and grow from the last nonzero year once it ends.
                anchor = None if curr_val == 0 else _recovery_anchor(param, history)
                if anchor is None:
                    current_df[col] = prev_df[col]
                    continue
                anchor_frame, anchor_val = anchor
                anchor_df = anchor_frame.tables[
                    anchor_frame.table_names.index(table_name)
                ]
                # Whole-column assignment, as below.
                current_df[col] = anchor_df[col] * (curr_val / anchor_val)
                continue

            factor = curr_val / prev_val
            # Whole-column assignment is load-bearing: the year frames may
            # be shallow copies sharing base-year buffers (pandas
            # copy-on-write), and assignment replaces just this column in
            # just this year's frame, leaving the shared buffers intact.
            current_df[col] = prev_df[col] * factor


def _uprating_parameter(column, system):
    """The parameter that ages ``column``, or None if nothing ages it.

    The index comes from ``MICRODATA_UPRATING_OVERRIDES`` first and from the
    column's variable ``uprating`` otherwise, with a national total resolved
    to its per-capita series (``_resolve_uprating_parameter``).
    """
    if column not in system.variables:
        return None
    uprating_path = MICRODATA_UPRATING_OVERRIDES.get(column) or getattr(
        system.variables[column], "uprating", None
    )
    if uprating_path is None:
        return None
    return _resolve_uprating_parameter(system.parameters, uprating_path)


def _storage_plan(dataset, end_year, system):
    """The last year to store, and the columns stored in the years after
    ``end_year``.

    Core uprates an input variable in a year after the stored ones from the
    latest stored year, by its index's growth since then, and keeps the
    stored value where the index is zero in that stored year. A column whose
    index is zero in ``end_year`` would then keep its ``end_year`` value in
    every later year, however the index recovers. So such a column is stored
    past ``end_year``, through the first later year at which each such index
    is nonzero: the extension ages those years from the last year each index
    was nonzero, as within the stored years, and core uprates the years
    after them from there. Each added year is checked again, since one of
    these indices can be zero again there.

    The added years store only those columns, and only where core reads the
    stored value as data (``_read_as_data``): a stored value of a variable
    with a formula would replace the formula there. Core computes every
    other variable in those years as it would if storage ended at
    ``end_year``: a formula variable by its formula, an input uprated or
    carried from its latest stored year. So an index that is nonzero in
    ``end_year``, or that only formula variables age on, neither adds a year
    nor stops one being added, whatever it does later: core uprates or
    computes its columns as when no year is added. The added years also
    keep each table's identifier and membership columns that are inputs
    (``_IDENTIFIERS``), which hold the values core would carry into them
    anyway, so each table keeps its rows and the dataset saves and loads
    whole. ``person_id`` has a formula, which numbers the people where no
    identifier is stored, so it is not kept.

    An index that is zero for good (through its last listed value, from
    which it never changes) needs no added year, wherever its zero starts:
    its columns are zero in every later year either way. A zero in
    ``end_year`` that reaches an undefined value first, or still lasts
    ``_MAX_YEARS_PAST_END`` years after ``end_year``, is treated the same
    way. The extension stores through ``end_year`` only, as when no index is
    zero, when one of the indices it searches is undefined in a year it
    would add, a year it would add ends more than ``_MAX_YEARS_PAST_END``
    years after ``end_year``, or one of those indices starts in an added
    year a zero that is not for good and does not end within that bound:
    storing that year would hold its columns at zero after the index
    recovers.

    Returns ``(last_year, columns)``, the columns the added years keep, with
    none when ``last_year`` is ``end_year``.
    """
    names = {column for table in dataset.tables for column in table.columns}
    at_end = f"{end_year}-01-01"
    params = {}
    columns = {}
    for table in dataset.tables:
        for column in table.columns:
            if column in _EXACT_YEAR_DERIVED_COLUMNS:
                # Generated years drop these, so they are never aged.
                continue
            try:
                param = _uprating_parameter(column, system)
            except ValueError:
                # A column whose index cannot be resolved fails when it is
                # aged, with the reason; the search need not say it first.
                continue
            if param is None or param(at_end) != 0:
                continue
            if not _read_as_data(column, system.variables[column], names):
                continue
            params[id(param)] = param
            columns.setdefault(id(param), []).append(column)
    recovering = [
        param
        for param in params.values()
        if _first_nonzero_year_after(param, end_year) is not None
    ]
    limit = end_year + _MAX_YEARS_PAST_END
    settled = set()
    last = end_year
    while True:
        ends = []
        for param in recovering:
            if id(param) in settled or param(f"{last}-01-01") != 0:
                continue
            end = _first_nonzero_year_after(param, last)
            if end is not None:
                ends.append(end)
            elif _zero_for_good(param, last):
                settled.add(id(param))
            else:
                return end_year, frozenset()
        if not ends:
            break
        later = max(ends)
        if later > limit or any(
            param(f"{year}-01-01") is None
            for param in recovering
            for year in range(last, later + 1)
        ):
            return end_year, frozenset()
        last = later
    if last == end_year:
        return end_year, frozenset()
    identifiers = {
        column
        for column in names & set(_IDENTIFIERS)
        if column in system.variables and system.variables[column].is_input_variable()
    }
    return last, frozenset(
        identifiers.union(
            *(columns[id(param)] for param in recovering),
        )
    )


def _read_as_data(column, variable, names):
    """Whether core reads a stored value of ``column`` as data, rather than
    in place of its variable's formula.

    It does for an input variable (no formula, ``adds`` or ``subtracts``),
    and for a column ``Microsimulation`` moves onto an input before it
    calculates anything: a pre-response aggregate (``PRE_RESPONSE_INPUTS``)
    moves to its pre-response variable, and a Social Security component to
    its reported source, unless ``names`` (the dataset's columns) also holds
    the component's ``_reported`` twin, which leaves the stored component as
    a final override. A stored value of any other variable replaces its
    formula in that year.
    """
    if variable.is_input_variable():
        return True
    from policyengine_us.tools.social_security_inputs import (
        SOCIAL_SECURITY_COMPONENTS,
    )
    from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (  # noqa: E501
        PRE_RESPONSE_INPUTS,
    )

    if column in PRE_RESPONSE_INPUTS:
        return True
    return column in SOCIAL_SECURITY_COMPONENTS and f"{column}_reported" not in names


def _only_columns(dataset, columns):
    """A copy of ``dataset`` that holds only ``columns``, each table with
    its rows. A table that holds none of them is left empty, so saving the
    dataset skips it."""
    tables = {}
    for name, table in zip(dataset.table_names, dataset.tables):
        kept = [column for column in table.columns if column in columns]
        tables[name] = table[kept] if kept else pd.DataFrame()
    return USSingleYearDataset(**tables, time_period=int(dataset.time_period))


def _zero_for_good(param, year):
    """Whether ``param``, zero in ``year``, is zero in every later year: in
    each year through the one after its last listed value, from which its
    value never changes, with that year at most ``_MAX_YEARS_PAST_END``
    years after ``year``."""
    listed = getattr(param, "values_list", None)
    if not listed:
        return True
    last_listed = max(int(entry.instant_str[:4]) for entry in listed)
    if last_listed + 1 > year + _MAX_YEARS_PAST_END:
        return False
    return all(
        param(f"{later}-01-01") == 0 for later in range(year + 1, last_listed + 2)
    )


def _first_nonzero_year_after(param, year):
    """The first year after ``year`` whose January 1 value of ``param`` is
    nonzero, or None.

    The search stops at an undefined value, after ``_MAX_YEARS_PAST_END``
    years, and after the year following ``param``'s last listed value, from
    which its value never changes. A parameter that lists no values is not
    searched.
    """
    listed = getattr(param, "values_list", None)
    if not listed:
        return None
    last_listed = max(int(entry.instant_str[:4]) for entry in listed)
    stop = min(year + _MAX_YEARS_PAST_END, last_listed + 1)
    for later in range(year + 1, stop + 1):
        value = param(f"{later}-01-01")
        if value is None:
            return None
        if value != 0:
            return later
    return None


def _recovery_anchor(param, history):
    """The latest frame in ``history`` at whose year ``param`` is nonzero,
    with that value, or None if it is zero at every one of them."""
    for frame in reversed(history):
        value = param(f"{int(frame.time_period)}-01-01")
        if value:
            return frame, value
    return None


def _resolve_uprating_parameter(parameters, path):
    """Resolve an uprating path, using the per-capita series for a national
    total.

    Weights grow with population, so a column uprated by a national total
    uses the total's per-capita sibling (see ``per_capita_uprating``). The
    overrides above name national totals and resolve through here. A tree
    that holds the total but not its sibling raises: falling back to the
    total would quietly count population growth twice.
    """
    if is_national_total_path(path):
        if _resolve_parameter(parameters, path) is None:
            return None
        per_capita = _resolve_parameter(parameters, per_capita_path(path))
        if per_capita is None:
            raise ValueError(
                f"{path} is a national total but {per_capita_path(path)} is "
                "missing from the parameter tree. Build the system with "
                "CountryTaxBenefitSystem, or call add_per_capita_uprating."
            )
        return per_capita
    if path.endswith(PER_CAPITA_SUFFIX) and is_national_total_path(
        path[: -len(PER_CAPITA_SUFFIX)]
    ):
        # An input already pointed at a derived series. If the total is in
        # the tree but the series is not, refuse rather than skip the column.
        series = _resolve_parameter(parameters, path)
        total = path[: -len(PER_CAPITA_SUFFIX)]
        if series is None and _resolve_parameter(parameters, total) is not None:
            raise ValueError(
                f"{path} is missing from the parameter tree, though {total} is "
                "in it. Build the system with CountryTaxBenefitSystem, or call "
                "add_per_capita_uprating."
            )
        return series
    return _resolve_parameter(parameters, path)


def _resolve_parameter(parameters, path):
    """Resolve a dotted parameter path like 'gov.bls.cpi.cpi_u'."""
    node = parameters
    for part in path.split("."):
        try:
            node = getattr(node, part)
        except AttributeError:
            return None
    return node
