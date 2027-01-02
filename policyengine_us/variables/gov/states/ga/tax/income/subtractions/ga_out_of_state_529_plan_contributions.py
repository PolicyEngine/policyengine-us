from policyengine_us.model_api import *


class ga_out_of_state_529_plan_contributions(Variable):
    value_type = float
    entity = Person
    label = "Contributions to qualifying out-of-state 529 plans for Georgia"
    unit = USD
    definition_period = YEAR
    default_value = 0
    min_value = 0
    documentation = (
        "Contributions to another state's qualified tuition program (529 plan) "
        "that the Georgia Department of Revenue lists as qualifying under "
        "O.C.G.A. § 48-7-27(a)(11.5). A plan qualifies only if its state grants "
        "a similar income tax deduction or credit for contributions to Georgia's "
        "Path2College 529 Plan; the Department publishes the list each year. "
        "Contributions made after the year but by the federal deadline for IRA "
        "contributions count for the year. Do not include these contributions "
        "in investment_in_529_plan_indv, which Georgia treats as Path2College "
        "contributions. Count each beneficiary once in "
        "count_529_contribution_beneficiaries, whichever plans fund it. The "
        "2026 IT-511 booklet does not say which Schedule 1 line takes these "
        "contributions: Line 10 is labelled Path2College 529 Plan and Line 12 "
        "Other Adjustments."
    )
    reference = (
        # O.C.G.A. § 48-7-27(a)(11.5), SB 556 (2026) Section 5-2, PDF pages 16-17
        "https://www.legis.ga.gov/api/legislation/document/20252026/249223#page=16",
        # PDF pages 9, 26, 49
        "https://dor.georgia.gov/document/document/2026-it-511-individual-income-tax-booklet/download#page=9",
    )
