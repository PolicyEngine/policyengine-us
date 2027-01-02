from policyengine_us.model_api import *


class ga_investment_in_529_plan_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia investment in 529 plan deduction"
    documentation = (
        "Contributions to the Path2College 529 Plan, capped per beneficiary by "
        "filing status, plus, for 2026 through 2030, contributions to "
        "qualifying out-of-state 529 plans under their own lower cap. The two "
        "together cannot exceed the Path2College cap. 529 contributions "
        "(investment_in_529_plan_indv) are treated as contributions to the "
        "Path2College 529 Plan; out-of-state contributions are entered in "
        "ga_out_of_state_529_plan_contributions. Only the head's and spouse's "
        "contributions and beneficiaries count; a dependent's belong on the "
        "dependent's own return. A beneficiary funded by both spouses counts "
        "once per tax unit, so enter that beneficiary in "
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
        # O.C.G.A. § 48-7-27(a)(11.5), SB 556 (2026) Section 5-2, PDF pages 16-17
        "https://www.legis.ga.gov/api/legislation/document/20252026/249223#page=16",
        # PDF pages 23, 26
        "https://dor.georgia.gov/document/document/2026-it-511-individual-income-tax-booklet/download#page=23",
    )
    defined_for = StateCode.GA

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ga.tax.income.subtractions.plan_529
        # The deduction goes on the contributor's return, so a dependent's
        # contributions and beneficiaries are left out.
        path2college = tax_unit_non_dep_add(
            tax_unit, period, ["investment_in_529_plan_indv"]
        )
        out_of_state = tax_unit_non_dep_add(
            tax_unit, period, ["ga_out_of_state_529_plan_contributions"]
        )
        filing_status = tax_unit("filing_status", period)
        beneficiaries = tax_unit_non_dep_add(
            tax_unit, period, ["count_529_contribution_beneficiaries"]
        )
        cap = p.cap[filing_status] * beneficiaries
        out_of_state_cap = p.out_of_state_cap[filing_status] * beneficiaries
        capped_path2college = min_(path2college, cap)
        capped_out_of_state = min_(out_of_state, out_of_state_cap)
        # O.C.G.A. § 48-7-27(a)(11.5)(C)-(D) limit the (11.1) and (11.5)
        # deductions together to the (11.1) cap of $4,000, or $8,000 jointly.
        return min_(capped_path2college + capped_out_of_state, cap)
