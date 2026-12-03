from policyengine_us.model_api import *


class wi_medical_care_insurance_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin medical care insurance subtraction"
    unit = USD
    definition_period = YEAR
    reference = (
        # Self-employed persons.
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/19",
        # Employees whose employer pays no part of the cost.
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/35",
        # Individuals with no employer and no self-employment income.
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/38",
        # Employees whose employer pays a portion of the cost.
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/42",
        # PDF pages 3-4: Schedule SB line 6 and Worksheets 1 and 2.
        "https://www.revenue.wi.gov/TaxForms2021/2021-ScheduleSB-inst.pdf#page=3",
        # PDF pages 2-3: Schedule SB line 6 and Worksheets 1 and 2.
        "https://www.revenue.wi.gov/TaxForms2025/2025-ScheduleSB-inst.pdf#page=2",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        # Schedule SB line 6. Self-employed persons, employees and people
        # with no employer each subtract 100 percent of the amount they paid
        # (subd. 19.a, 35.a, 38.a and 42.a), so no employment test is needed.
        # The premium aggregate already leaves out employer-paid premiums and
        # pretax payroll deductions, which Wisconsin does not allow, and
        # includes Medicare Part B premiums, which it does. Premiums are taken
        # as paid net of any advance premium tax credit, with no premium tax
        # credit reconciliation at filing (Worksheets 1 and 2, lines 2-7).
        # Premiums the head and spouse paid count; a dependent who pays their
        # own premiums claims them on their own return.
        premiums = tax_unit_non_dep_add(
            tax_unit, period, ["medical_expense_health_insurance_premiums"]
        )
        # Subd. 19.b, 35.b, 38.b and 42.b: subtract the premiums deducted in
        # computing federal adjusted gross income (the self-employed health
        # insurance deduction, Worksheet 1 line 2), not counting the part of
        # that deduction for long-term care insurance.
        deducted_federally = tax_unit(
            "itemized_medical_expenses_excluded_premiums", period
        )
        uncapped = max_(0, premiums - deducted_federally)
        # Worksheet 1 line 9 and Worksheet 2 line 6: Form 1 line 5 (federal
        # adjusted gross income plus additions) less the other Schedule SB
        # subtractions, floored at zero.
        p = parameters(period).gov.states.wi.tax.income.subtractions
        other_subtractions = max_(0, tax_unit_non_dep_add(tax_unit, period, p.sources))
        income_before_subtraction = (
            add(tax_unit, period, ["adjusted_gross_income", "wi_additions"])
            - other_subtractions
        )
        return min_(uncapped, max_(0, income_before_subtraction))
