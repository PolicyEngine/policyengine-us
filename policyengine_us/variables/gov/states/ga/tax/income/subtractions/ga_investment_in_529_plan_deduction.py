from policyengine_us.model_api import *


class ga_investment_in_529_plan_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia investment in 529 plan deduction"
    documentation = (
        "Contributions to the Path2College 529 Plan, capped per beneficiary by "
        "filing status. 529 contributions (investment_in_529_plan_indv) are "
        "treated as contributions to the Path2College 529 Plan. Only the "
        "head's and spouse's contributions "
        "and beneficiaries count; a dependent's belong on the dependent's own "
        "return. A beneficiary funded by both spouses counts once per tax "
        "unit, so enter that beneficiary in "
        "count_529_contribution_beneficiaries for one spouse only."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        # O.C.G.A. § 48-7-27(a)(11.1)
        "https://gov.georgia.gov/document/signed-legislation/hb-266pdf/download#page=1",
        "https://www.law.cornell.edu/regulations/georgia/Ga-Comp-R-Regs-R-560-7-4-.04",
        "https://dor.georgia.gov/document/document/2022-it-511-individual-income-tax-booklet/download#page=16",
        "https://dor.georgia.gov/document/document/2025-it-511-individual-income-tax-booklet/download#page=23",  # Path2College 529 deduction - $4,000 per beneficiary
    )
    defined_for = StateCode.GA

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ga.tax.income.subtractions.plan_529
        # The deduction goes on the contributor's return, so a dependent's
        # contributions and beneficiaries are left out.
        contributions = tax_unit_non_dep_add(
            tax_unit, period, ["investment_in_529_plan_indv"]
        )
        filing_status = tax_unit("filing_status", period)
        beneficiaries = tax_unit_non_dep_add(
            tax_unit, period, ["count_529_contribution_beneficiaries"]
        )
        cap = p.cap[filing_status] * beneficiaries
        return min_(contributions, cap)
