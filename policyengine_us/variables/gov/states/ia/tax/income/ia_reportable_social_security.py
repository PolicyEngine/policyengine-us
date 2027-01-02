from policyengine_us.model_api import *


class ia_reportable_social_security(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa reportable social security benefits"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue.iowa.gov/media/2650/download?inline#page=11",
        "https://revenue.iowa.gov/media/2721/download?inline#page=10",
    )
    defined_for = StateCode.IA

    def formula(tax_unit, period, parameters):
        # The worksheet takes the head's and spouse's amounts from their federal
        # return; a tax unit dependent's benefits and interest are on the
        # dependent's own return.
        benefits = tax_unit_non_dep_add(tax_unit, period, ["social_security"])
        p = parameters(period).gov.states.ia.tax.income
        fraction = p.reportable_social_security.fraction
        # Federal AGI includes taxable benefits and deducts student loan
        # interest. Iowa uses half of gross benefits and excludes the student
        # loan interest deduction from the line 8 adjustments.
        income = (
            fraction * benefits
            + tax_unit("adjusted_gross_income", period)
            - add(tax_unit, period, ["taxable_social_security"])
            + tax_unit_non_dep_add(tax_unit, period, ["tax_exempt_interest_income"])
            + tax_unit_non_dep_add(tax_unit, period, ["student_loan_interest_ald"])
        )
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        lived_with_spouse = tax_unit("cohabitating_spouses", period)
        deduction = where(
            separate & lived_with_spouse,
            0,
            p.reportable_social_security.deduction[filing_status],
        )
        return fraction * min_(benefits, max_(0, income - deduction))
