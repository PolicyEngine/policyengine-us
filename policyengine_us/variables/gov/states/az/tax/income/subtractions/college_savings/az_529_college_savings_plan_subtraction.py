from policyengine_us.model_api import *


class az_529_college_savings_plan_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arizona 529 college savings plan subtraction"
    unit = USD
    reference = (
        # A.R.S. 43-1022(19)
        "https://www.azleg.gov/ars/43/01022.htm",
        # 2025 Form 140 instructions, line 34 (box 34a)
        "https://azdor.gov/sites/default/files/document/FORMS_INDIVIDUAL_2025_140i.pdf#page=16",
        "https://azdor.gov/sites/default/files/2023-03/FORMS_INDIVIDUAL_2022_140i.pdf#page=15",
    )
    definition_period = YEAR
    defined_for = StateCode.AZ

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.az.tax.income.subtractions.college_savings

        filing_status = tax_unit("az_filing_status", period)
        contributions_529 = tax_unit("investment_in_529_plan", period)

        cap_per_beneficiary = p.cap[filing_status]
        # count_529_contribution_beneficiaries counts the beneficiaries of each
        # person's own contributions, so a couple's beneficiaries are the sum
        # of both spouses' counts, on a joint return or on separate returns.
        # A.R.S. 43-1022(19) lets either spouse filing separately take the
        # whole subtraction but limits the couple to $4,000 per beneficiary in
        # total. Capping each separate return at $4,000 times its own count
        # keeps the couple within $4,000 times the summed count, so the
        # combined limit needs no separate step.
        beneficiaries = add(tax_unit, period, ["count_529_contribution_beneficiaries"])
        cap = cap_per_beneficiary * beneficiaries

        return min_(contributions_529, cap)
