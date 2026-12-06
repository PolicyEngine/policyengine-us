from policyengine_us.model_api import *


class az_increased_standard_deduction_for_charitable_contributions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arizona increased standard deduction for charitable contributions"
    unit = USD
    reference = (
        "https://www.azleg.gov/ars/43/01041.htm",
        "https://www.azleg.gov/ars/43/01088.htm",
        # 2020 Form 140 booklet, Standard Deduction Increase for Charitable
        # Contributions worksheet, Note 1 and line 5C.
        "https://azdor.gov/sites/default/files/2023-03/FORMS_INDIVIDUAL_2020_140BOOKLET.pdf#page=25",
    )
    definition_period = YEAR
    defined_for = StateCode.AZ

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.az.tax.income.deductions.standard.increased
        charitable_deduction = tax_unit("charitable_deduction", period)
        charitable_contributions_credit = tax_unit(
            "az_charitable_contributions_credit_potential", period
        )
        # 2020 worksheet line 5C: contributions already deducted on the
        # federal return by a filer who did not itemize (line 10b).
        federal_non_itemizer_deduction = tax_unit(
            "charitable_contributions_ald", period
        )
        charitable_deduction_after_credit = max_(
            charitable_deduction
            - federal_non_itemizer_deduction
            - charitable_contributions_credit,
            0,
        )
        return p.rate * charitable_deduction_after_credit

    def formula_2026(tax_unit, period, parameters):
        p = parameters(period).gov.states.az.tax.income.deductions.standard.increased
        person = tax_unit.members
        donations = person("total_charitable_donations", period)
        filer = person("is_tax_unit_head_or_spouse", period)
        contributions = tax_unit.sum(where(filer, donations, 0))

        credit = tax_unit("az_charitable_contributions_credit_potential", period)
        # Match the credit exclusion to the year the contribution was paid.
        late_payment = "az_charitable_credit_contributions_paid_after_year_end"
        paid_next_year = max_(tax_unit(late_payment, period), 0)
        credited_last_year = max_(tax_unit(late_payment, period.last_year), 0)
        credit_for_this_years_payments = (
            max_(credit - paid_next_year, 0) + credited_last_year
        )
        contributions_after_credit = max_(
            contributions - credit_for_this_years_payments, 0
        )

        filing_status = tax_unit("az_filing_status", period)
        return min_(contributions_after_credit, p.cap[filing_status])
