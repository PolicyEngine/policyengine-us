from policyengine_us.model_api import *


class va_utility_interconnect_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia utility interconnect triggering project expense deduction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-322.03/",
        # PDF page 31, Schedule ADJ deduction code 119
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2026-760-instructions.pdf#page=31",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.va.tax.income.deductions.utility_interconnect
        expenses = tax_unit("va_utility_interconnect_upgrade_expenses", period)
        return where(p.in_effect, expenses, 0)
