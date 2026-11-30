from policyengine_us.model_api import *


class wi_itemized_deduction_credit_contribution_base(Variable):
    value_type = float
    entity = TaxUnit
    label = "Contribution base for Wisconsin's itemized deduction credit"
    unit = USD
    documentation = (
        "Federal adjusted gross income as computed for Wisconsin (Schedule I), "
        "which the limits on charitable gifts use. Wisconsin's Code predates "
        "the rise in the dependent care exclusion to $7,500 ($3,750 for a "
        "separate return) from 2026, so the difference goes back into income. "
        "Other Schedule I adjustments are not modeled."
    )
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        # Wis. Stat. 71.01(6)(n): the Internal Revenue Code as amended to
        # December 31, 2022, for taxable years beginning after 2022.
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/01/6/n",
        # AGI-based limits use Form 1 line 3. PDF page 16
        "https://www.revenue.wi.gov/TaxForms2025/2025-Form1-Inst.pdf#page=16",
        # Wisconsin Tax Bulletin 234: dependent care assistance. PDF page 2
        "https://www.revenue.wi.gov/WisconsinTaxBulletin/234-07-31-WTB.pdf#page=2",
    )

    def formula(tax_unit, period, parameters):
        federal_exclusion = tax_unit("dependent_care_assistance_exclusion", period)
        # The 2022 parameters hold the exclusion cap in Wisconsin's Code.
        cap = parameters(
            "2022-12-31"
        ).gov.irs.gross_income.dependent_care_assistance_programs.reduction_amount
        wi_cap = where(
            tax_unit("cdcc_treated_as_unmarried", period),
            cap["SINGLE"],
            cap[tax_unit("filing_status", period)],
        )
        addition = max_(federal_exclusion - wi_cap, 0)
        return max_(tax_unit("adjusted_gross_income", period) + addition, 0)
