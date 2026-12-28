from policyengine_us.model_api import *


class nj_business_increment(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey business increment"
    unit = USD
    documentation = (
        "The business increment for the New Jersey alternative business "
        "calculation (Schedule NJ-BUS-2, line 9): regular business income "
        "less alternative business income, with an alternative business "
        "loss counted as zero."
    )
    definition_period = YEAR
    reference = (
        # N.J.S.A. 54A:3-9(c)(2)
        "https://pub.njleg.state.nj.us/Bills/2010/PL11/60_.HTM",
        "https://pub.njleg.state.nj.us/Bills/2026/PL26/22_.HTM",
        # 2026 Schedule NJ-BUS-2, lines 7-9
        "https://www.nj.gov/treasury/taxation/pdf/current/resbus2.pdf#page=1",
    )
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        regular = tax_unit("nj_regular_business_income", period)
        # Line 8: "If loss, enter zero here." The loss is carried forward
        # instead (line 12; N.J.S.A. 54A:3-9(b)).
        alternative = max_(tax_unit("nj_alternative_business_income", period), 0)
        return max_(regular - alternative, 0)
