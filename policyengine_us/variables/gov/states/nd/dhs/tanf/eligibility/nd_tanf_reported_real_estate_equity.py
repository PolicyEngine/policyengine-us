from policyengine_us.model_api import *


class nd_tanf_reported_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Real estate equity the unit reports for North Dakota TANF"
    documentation = (
        "The unit's own share of available, nonexempt equity in real estate other "
        "than its home, after reasonable liquidation costs. Report 0 when none is "
        "countable, for example while the unit makes a good-faith effort to sell. A "
        "unit that co-owns property with people outside the unit, including others in "
        "the same home, reports its members' equal shares. The amount applies to every "
        "month of the year. Enter one amount for each year, not for a single month. "
        "When equity changes within a year, enter nd_tanf_countable_real_estate_equity "
        "for the months concerned. -1 means the unit has not reported an amount."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.ND
    reference = (
        # N.D.A.C. 75-02-01.2-21(1)(e), -23(6) and -25, PDF pages 18-19, 21
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=18",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_05_10.htm",
    )

    def formula(spm_unit, period, parameters):
        # Return the missing-report sentinel before Core can carry or uprate
        # an earlier input. An explicit zero still overrides household equity.
        return spm_unit.filled_array(-1)
