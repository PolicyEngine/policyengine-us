from policyengine_us.model_api import *


class ga_veteran_survivor_income_exclusion(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia exclusion of income received by survivors of deceased veterans"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.GA
    documentation = (
        "Military retirement survivor benefit payments that Georgia subtracts "
        "from federal adjusted gross income in full, at any age. The 2026 "
        "IT-511 booklet names no Schedule 1 line for this subtraction, which "
        "leaves Line 12, Other Adjustments."
    )
    reference = (
        # O.C.G.A. § 48-7-27(a)(5)(E)(ii), shown as existing law in HB 1437
        # (2022) Section 2-3, lines 186-188.
        "https://www.legis.ga.gov/api/legislation/document/20212022/212122#page=9",
        # 2021 IT-511, Schedule 1 Subtractions, item 25.
        "https://dor.georgia.gov/document/booklet/2021-it-511-individual-income-tax-booklet/download#page=17",
        # 2026 IT-511, Subtractions.
        "https://dor.georgia.gov/document/document/2026-it-511-individual-income-tax-booklet/download#page=25",
    )

    def formula(tax_unit, period, parameters):
        # O.C.G.A. § 48-7-27(a)(5)(E)(ii) excludes, without regard to age and
        # with no cap, income a surviving family member receives based on the
        # service record of a deceased veteran. A dependent's annuity belongs
        # on the dependent's own return, so only the filers' annuities count.
        return tax_unit_non_dep_add(
            tax_unit, period, ["military_retirement_pay_survivors"]
        )
