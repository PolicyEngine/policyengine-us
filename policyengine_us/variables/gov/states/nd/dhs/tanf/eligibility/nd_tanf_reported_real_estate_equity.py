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


def _set_reported_equity(holder, period, array):
    """Fill each month of a year where the unit has no report of its own.

    Core's own dispatch copies a month's stored values into the later months for
    every unit, so one unit's annual report would extend another's monthly one.
    """
    refuse_on_read_only(getattr(holder, "simulation", None), "set_input")
    if period.unit != periods.YEAR:
        raise ValueError(
            "nd_tanf_reported_real_estate_equity takes single months or years, "
            f"not '{period}'."
        )
    array = holder._to_array(array, validate_nan=True)
    branch_name = get_input_branch(holder)
    stop = period.start.offset(period.size, period.unit)
    month = period.start.period(periods.MONTH)
    while month.start < stop:
        reported = get_stored_input(holder, month, branch_name)
        values = array if reported is None else where(reported >= 0, reported, array)
        _store_input(holder, month, values, branch_name)
        month = month.offset(1)
    _drop_calculated_overlapping(holder, period, branch_name)


class nd_tanf_reported_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Real estate equity the unit reports for North Dakota TANF"
    documentation = (
        "The unit's own share of available, nonexempt equity in real estate other "
        "than its home, after reasonable liquidation costs, for the month. Report 0 "
        "when none is countable, for example while the unit makes a good-faith effort "
        "to sell. A unit that co-owns property with people outside the unit, including "
        "others in the same home, reports its members' equal shares. An amount "
        "entered for a year applies to each month without its own amount. -1 means the "
        "unit has not reported an amount."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    set_input = _set_reported_equity
    default_value = -1
    defined_for = StateCode.ND
    reference = (
        # N.D.A.C. 75-02-01.2-21(1)(e), -23(6) and -25, PDF pages 18-19, 21
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=18",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_05_10.htm",
    )

    def formula(spm_unit, period, parameters):
        # Without a formula, Core would carry an earlier month's report forward.
        return spm_unit.filled_array(-1)
