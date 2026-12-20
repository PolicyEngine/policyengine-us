from policyengine_core import periods
from policyengine_core.errors.read_only_simulation_error import (
    refuse_on_read_only,
)
from policyengine_core.holders.helpers import (
    _drop_calculated_overlapping,
    _store_input,
    get_input_branch,
    get_stored_input,
)

from policyengine_us.model_api import *


def _validate_override_input_periods(simulation):
    """Reject multi-month selectors (e.g. month:2026-01:3) that Core does not dispatch."""
    holder = simulation.get_holder("sc_tanf_other_real_estate_equity_override")
    visible_branches = set(simulation._get_visible_branch_names())
    input_keys = getattr(simulation, "_user_input_keys", set())
    for branch_name, stored_period in holder.get_known_branch_periods():
        if (
            branch_name in visible_branches
            and stored_period.unit == periods.MONTH
            and stored_period.size != 1
            and (
                "sc_tanf_other_real_estate_equity_override",
                branch_name,
                stored_period,
            )
            in input_keys
        ):
            raise ValueError(
                "sc_tanf_other_real_estate_equity_override does not support "
                f"multi-month period '{stored_period}'; supply single-month or "
                "annual periods instead."
            )


def _set_override_input(holder, period, array):
    """Dispatch annual overrides across months while preserving unit-level monthly inputs."""
    refuse_on_read_only(getattr(holder, "simulation", None), "set_input")
    array = holder._to_array(array, validate_nan=True)
    if period.unit != periods.YEAR:
        raise ValueError(
            "sc_tanf_other_real_estate_equity_override only supports single-month "
            f"or annual periods, got '{period}'."
        )
    after_instant = period.start.offset(period.size, period.unit)
    branch_name = get_input_branch(holder)
    sub_period = period.start.period(periods.MONTH)
    while sub_period.start < after_instant:
        existing_input = get_stored_input(holder, sub_period, branch_name)
        if existing_input is None:
            _store_input(holder, sub_period, array, branch_name)
        else:
            # Keep any unit's explicit monthly override (>= 0) while filling
            # unset sentinel (-1) entries from the annual override.
            merged = np.where(existing_input >= 0, existing_input, array)
            _store_input(holder, sub_period, merged, branch_name)
        sub_period = sub_period.offset(1)
    _drop_calculated_overlapping(holder, period, branch_name)


class sc_tanf_other_real_estate_equity_override(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Carolina TANF non-homestead real estate equity override"
    documentation = (
        "Optional non-negative unit-level non-homestead real estate equity "
        "override for a South Carolina TANF assistance unit. Leave unset "
        "(default -1) to use the unit's prorated share of "
        "household_other_real_estate_equity; set to 0 or a positive amount "
        "for a month or year to override for that unit without affecting "
        "other households."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = -1
    set_input = _set_override_input
    defined_for = StateCode.SC
    reference = (
        "https://www.scstatehouse.gov/coderegs/Chapter%20114.pdf#page=211",
        "https://dss.sc.gov/media/bxwc1jdj/tanf-policy-manual-volume-67-final.pdf#page=91",
        "https://dss.sc.gov/media/bxwc1jdj/tanf-policy-manual-volume-67-final.pdf#page=100",
    )

    def formula(spm_unit, period, parameters):
        # Return sentinel -1 for any month without an explicit input so Core
        # does not carry forward an earlier period's override.
        _validate_override_input_periods(spm_unit.simulation)
        return np.full(spm_unit.count, -1.0, dtype=np.float32)
