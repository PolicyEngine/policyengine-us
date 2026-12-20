from functools import wraps

from policyengine_us.model_api import *


_OVERRIDE_VAR_NAME = "sc_tanf_other_real_estate_equity_override"


def _validate_override_period(variable, period):
    """Preserve Core's whole-month period validation for stock dispatch."""
    try:
        from policyengine_core.holders.holder import _selected_input_period

        return _selected_input_period(variable, period)
    except ImportError:
        from policyengine_core import periods
        from policyengine_core.errors import PeriodMismatchError

        unit = variable.definition_period
        start = period.start
        end = start.offset(period.size, period.unit)
        date = period.unit == periods.DAY and period.size == 1
        whole = end.day == 1
        if period.size < 1 or start.day != 1 or not (date or whole):
            message = f"{variable.name} needs whole {unit}s, got {period} starting on {start}."
            raise PeriodMismatchError(variable.name, period, unit, message)
        if date:
            return start.period(unit)
        return period


def _normalize_override_input_buffer(builder, population):
    """Expand and merge per-unit override inputs by month before Core sets them."""
    if _OVERRIDE_VAR_NAME not in builder.input_buffer:
        return
    try:
        holder = population.get_holder(_OVERRIDE_VAR_NAME)
    except ValueError:
        return
    variable = holder.variable
    if variable.is_neutralized:
        return

    from policyengine_core import periods

    plural_key = population.entity.plural
    count = (
        builder.get_count(plural_key)
        if plural_key in builder.entity_counts
        else population.count
    )
    raw_buffer = builder.input_buffer[_OVERRIDE_VAR_NAME]
    passthrough = {}
    expanded = []

    for period_str, values in raw_buffer.items():
        period_value = periods.period(period_str)
        if period_value is None or period_value.unit == periods.ETERNITY:
            passthrough[period_str] = values
            continue
        if variable.end is not None and period_value.start.date > variable.end:
            continue
        selected = _validate_override_period(variable, period_value)
        months = []
        sub = selected.start.period(MONTH)
        while sub.start <= selected.stop:
            if variable.end is None or sub.start.date <= variable.end:
                months.append(sub)
            sub = sub.offset(1)
        if not months:
            continue
        tiled = np.tile(values, count // len(values))
        arr = np.asarray(tiled, dtype=variable.dtype)
        # Apply shorter spans first so explicit monthly overrides take
        # precedence over multi-month spans or full-year overrides, and prefer
        # axis-expanded arrays (already length `count`) over unexpanded inputs.
        is_unexpanded = 0 if len(values) == count else 1
        expanded.append(
            (
                (len(months), is_unexpanded, periods.key_period_size(period_value)),
                months,
                arr,
            )
        )

    expanded.sort(key=lambda item: item[0])
    merged = dict(passthrough)
    for _key, months, arr in expanded:
        for sub in months:
            sub_str = str(sub)
            if sub_str not in merged:
                merged[sub_str] = arr.copy()
            else:
                existing = merged[sub_str]
                merged[sub_str] = np.where(
                    (existing >= 0) | np.isnan(existing), existing, arr
                )

    builder.input_buffer[_OVERRIDE_VAR_NAME] = merged


def _install_override_buffer_normalization():
    """Normalize override period buffers after axes expand and before Core sets inputs."""
    from policyengine_core.holders.helpers import refuse_on_read_only
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    orig = SimulationBuilder.finalize_variables_init
    if getattr(orig, "_normalizes_sc_tanf_override_buffer", False):
        return

    @wraps(orig)
    def wrapped_finalize_variables_init(self, population):
        refuse_on_read_only(
            getattr(population, "simulation", None),
            "SimulationBuilder.finalize_variables_init",
        )
        _normalize_override_input_buffer(self, population)
        return orig(self, population)

    wrapped_finalize_variables_init._normalizes_sc_tanf_override_buffer = True
    SimulationBuilder.finalize_variables_init = wrapped_finalize_variables_init


_install_override_buffer_normalization()


def _set_input_merge_override_by_period(holder, period, array):
    """Apply a larger-period override per unit without erasing other units' overrides."""
    from policyengine_core.holders.helpers import (
        _drop_calculated_overlapping,
        _store_input,
        get_input_branch,
        get_stored_input,
        refuse_on_read_only,
    )

    refuse_on_read_only(getattr(holder, "simulation", None), "set_input")
    array = holder._to_array(array, validate_nan=True)
    selected = _validate_override_period(holder.variable, period)
    stop = selected.stop
    branch_name = get_input_branch(holder)
    sub_period = selected.start.period(MONTH)
    while sub_period.start <= stop:
        existing = get_stored_input(holder, sub_period, branch_name)
        if existing is None:
            _store_input(holder, sub_period, array.copy(), branch_name)
        else:
            merged = np.where(existing >= 0, existing, array)
            _store_input(holder, sub_period, merged, branch_name)
        sub_period = sub_period.offset(1)
    _drop_calculated_overlapping(holder, selected, branch_name)


class sc_tanf_other_real_estate_equity_override(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Carolina TANF non-homestead real estate equity override"
    documentation = (
        "Optional non-negative unit-level non-homestead real estate equity "
        "override for a South Carolina TANF assistance unit. Leave unset "
        "(default -1) to use the unit's prorated share of "
        "household_other_real_estate_equity; set to 0 or a positive amount "
        "to override for that unit without affecting other households."
    )
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    default_value = -1
    defined_for = StateCode.SC
    set_input = _set_input_merge_override_by_period
    reference = (
        "https://www.scstatehouse.gov/coderegs/Chapter%20114.pdf#page=211",
        "https://dss.sc.gov/media/bxwc1jdj/tanf-policy-manual-volume-67-final.pdf#page=91",
        "https://dss.sc.gov/media/bxwc1jdj/tanf-policy-manual-volume-67-final.pdf#page=100",
    )

    def formula(spm_unit, period, parameters):
        # Return sentinel -1 for any month without an explicit input so Core
        # does not carry forward another month's override across months.
        return np.full(spm_unit.count, -1.0, dtype=np.float32)
