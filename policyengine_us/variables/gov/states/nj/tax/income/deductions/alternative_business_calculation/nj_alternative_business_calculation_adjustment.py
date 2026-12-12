from policyengine_us.model_api import *


class nj_alternative_business_calculation_adjustment(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey alternative business calculation adjustment"
    unit = USD
    documentation = (
        "The share of the business increment New Jersey subtracts from "
        "taxable income (Schedule NJ-BUS-2, line 11; NJ-1040 line 35). From "
        "2026 the share depends on gross income, NJ-1040 line 29."
    )
    definition_period = YEAR
    reference = (
        # N.J.S.A. 54A:3-9(c)(3)
        "https://pub.njleg.state.nj.us/Bills/2010/PL11/60_.HTM",
        "https://pub.njleg.state.nj.us/Bills/2026/PL26/22_.HTM",
        # 2026 Schedule NJ-BUS-2, lines 10-11
        "https://www.nj.gov/treasury/taxation/pdf/current/resbus2.pdf#page=1",
        # 2026 NJ-1040 instructions, line 35
        "https://www.nj.gov/treasury/taxation/pdf/current/1040i.pdf#page=26",
    )
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.nj.tax.income.deductions.alternative_business_calculation
        increment = tax_unit("nj_business_increment", period)
        # Gross income is NJ-1040 line 29, which nj_agi reports. The 2026
        # tiers are "no more than" band tops, so right=True.
        gross_income = tax_unit("nj_agi", period)
        return increment * p.rate.calc(gross_income, right=True)
