from policyengine_us.model_api import *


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
    after_instant = period.start.offset(period.size, period.unit)
    branch_name = get_input_branch(holder)
    sub_period = period.start.period(MONTH)
    while sub_period.start < after_instant:
        existing = get_stored_input(holder, sub_period, branch_name)
        if existing is None:
            _store_input(holder, sub_period, array.copy(), branch_name)
        else:
            merged = np.where(existing >= 0, existing, array)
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
