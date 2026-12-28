from policyengine_us.model_api import *


class mn_public_pension_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota public pension subtraction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0132#stat.290.0132.34",
        "https://www.revenue.state.mn.us/sites/default/files/2026-07/m1qpen-25.pdf#page=2",
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1qpen-26.pdf#page=2",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        # Only pension payments included in federal AGI qualify, which
        # excludes dependents' income; dependents report it on their own
        # return.
        qualified_pension_income = tax_unit_non_dep_sum(
            "mn_qualified_public_pension_income", tax_unit, period
        )
        p = parameters(period).gov.states.mn.tax.income.subtractions.pension_income
        filing_status = tax_unit("filing_status", period)
        cap = p.cap[filing_status]
        capped_pension_income = min_(qualified_pension_income, cap)
        agi = tax_unit("adjusted_gross_income", period)
        agi_threshold = p.reduction.start[filing_status]
        excess = max_(0, agi - agi_threshold)
        reduced_agi_fraction = np.ceil(excess / p.reduction.increment)
        percentage = min_(p.reduction.rate * reduced_agi_fraction, 1)
        reduction = capped_pension_income * percentage
        return max_(capped_pension_income - reduction, 0)
