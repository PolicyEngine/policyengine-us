from policyengine_us.model_api import *


class wi_529_plan_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin deduction for contributions to 529 plans"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.edvest.com/learn/tax-benefits/",
        "https://dfi.wi.gov/Pages/EducationalServices/CollegeSavingsCareerPlanning/CollegeSavingsProgram.aspx",
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/32/a",
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleCS-Inst.pdf#page=1",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.wi.tax.income.subtractions.plan_529
        contributions = tax_unit("investment_in_529_plan", period)
        filing_status = tax_unit("filing_status", period)
        beneficiaries = add(
            tax_unit,
            period,
            ["count_529_contribution_beneficiaries"],
        )
        # Wis. Stat. 71.05(6)(b)32.a limits each contributor who is married
        # and files separately to the separate cap; a married head of
        # household files separately (2026 Schedule CS instructions, page 1).
        married_head_of_household = tax_unit("wi_married_head_of_household", period)
        cap_per_beneficiary = where(
            married_head_of_household, p.cap["SEPARATE"], p.cap[filing_status]
        )
        cap = cap_per_beneficiary * beneficiaries
        return min_(contributions, cap)
