from policyengine_us.model_api import *
from policyengine_core.periods import instant


class snap_federal_share(Variable):
    value_type = float
    entity = SPMUnit
    label = "Federal share of SNAP benefit costs"
    documentation = (
        "Share of the federal SNAP allotment that the federal government pays "
        "for the household's state in this month. It can change on October 1, "
        "so the value read for a year is December's. The cost variables use "
        "the monthly value."
    )
    unit = "/1"
    definition_period = MONTH
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2013/",
        "https://www.govinfo.gov/content/pkg/BILLS-119hr11270enr/pdf/BILLS-119hr11270enr.pdf#page=123",
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=14",
    )

    def formula(spm_unit, period, parameters):
        # Read only these parameters for each month, not the whole tree.
        p = parameters.gov.usda.snap.cost_share(period)
        if not p.in_effect:
            return np.ones(spm_unit.count)
        # Each rate starts on October 1 of the fiscal year that it measures, so
        # the same month three years earlier falls in the third fiscal year
        # before this one.
        rate_date = instant(period).offset(-int(p.error_rate_lag), "year")
        rates = parameters.gov.usda.snap.cost_share.payment_error_rate(rate_date)
        # USDA publishes rates for the 50 states, DC, Guam and the Virgin
        # Islands. Under 7 USC 2012(r), a qualifying tribal organization can
        # participate as a State agency. The model has no separate state code
        # for its reservation. Use a listed code for missing rates during
        # lookup, then return the full federal share for those households.
        state = spm_unit.household("state_code_str", period)
        listed_states = list(rates)
        has_rate = np.isin(state, listed_states)
        # Keep the rate out of a variable of its own. Variables hold 32-bit
        # numbers, which would put exactly 6 or 8 percent in the tier below.
        rate = rates[where(has_rate, state, listed_states[0])]
        return where(has_rate, 1 - p.state_share.calc(rate), 1)
