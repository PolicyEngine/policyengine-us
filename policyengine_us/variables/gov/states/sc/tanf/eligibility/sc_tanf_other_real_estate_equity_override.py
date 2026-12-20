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


def _canonical_override_period_str(variable, period_str):
    """Normalize equivalent single-month selectors (e.g. 2026-02-01, day:2026-02-01:28) to YYYY-MM."""
    from policyengine_core import periods

    period = periods.period(period_str)
    if period is None:
        return period_str
    selected = _validate_override_period(variable, period)
    end = selected.start.offset(selected.size, selected.unit)
    if end == selected.start.offset(1, periods.MONTH):
        return str(selected.start.period(periods.MONTH))
    if selected.start.month == 1 and end == selected.start.offset(1, periods.YEAR):
        return str(selected.start.period(periods.YEAR))
    return period_str


def _install_override_period_normalization():
    """Normalize equivalent period selectors per unit before Core batches inputs."""
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    orig = SimulationBuilder.add_variable_value
    if getattr(orig, "_normalizes_sc_tanf_override_period", False):
        return

    @wraps(orig)
    def wrapped_add_variable_value(
        self, entity, variable, instance_index, instance_id, period_str, value
    ):
        if variable.name == _OVERRIDE_VAR_NAME and value is not None:
            period_str = _canonical_override_period_str(variable, period_str)
        return orig(
            self, entity, variable, instance_index, instance_id, period_str, value
        )

    wrapped_add_variable_value._normalizes_sc_tanf_override_period = True
    SimulationBuilder.add_variable_value = wrapped_add_variable_value


_install_override_period_normalization()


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
