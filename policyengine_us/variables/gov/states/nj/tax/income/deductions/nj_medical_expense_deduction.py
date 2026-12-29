from policyengine_us.model_api import *


class nj_medical_expense_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey medical expense deduction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NJ
    documentation = (
        "The filers' separate self-employed health insurance deduction plus "
        "medical expenses above the state floor, excluding premiums already "
        "deducted separately. Worksheet F counts medical expenses the filers "
        "paid for themselves and their dependents. Premium inputs follow payer "
        "attribution: each person reports the premiums they paid, including "
        "family coverage regardless of who is covered. So the head's and "
        "spouse's premiums count, and a dependent's own premium payments, "
        "after-tax or through payroll, do not. "
        "For a legacy supplied subtotal, the formula subtracts any "
        "dependents' deducted premiums still included after the reported "
        "exclusion."
    )
    reference = (
        "https://pub.njleg.gov/bills/9899/PL99/222_.HTM",
        "https://www.nj.gov/treasury/taxation/njit13.shtml",
        "https://www.nj.gov/treasury/taxation/pdf/pubs/tb/tb39r.pdf#page=1",
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2025/1040i.pdf#page=25",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nj.tax.income.deductions.medical_expenses
        # Worksheet F line 5 applies to the self-employed filer under C.54A:3-5.
        # A dependent's self-employment income and deduction go on their own
        # return, outside the filers' nj_agi.
        self_employed_medical_expense_deduction = tax_unit(
            "nj_self_employed_health_insurance_deduction", period
        )
        # C.54A:3-3 excludes premiums counted by the separate SE deduction
        # under C.54A:3-5, including a dependent's deduction on their own
        # return.
        # The computed federal base and supplied Schedule A subtotals already
        # exclude dependent-paid health premiums. Other supplied subtotals
        # retain the state medical exclusion for dependents' premiums beyond
        # any already covered by the reported exclusion above the filers' own.
        excluded_dependent_premiums = 0
        deducted_filer_premiums = 0
        if has_input_for_period(
            tax_unit.simulation, "itemized_medical_expenses", period
        ):
            dependent_exclusion = tax_unit(
                "itemized_medical_expenses_excluded_dependent_premiums", period
            )
            # The filer-only marker also means no dependent premiums remain.
            dependent_exclusion = where(
                tax_unit("itemized_medical_expenses_filer_only", period),
                0,
                dependent_exclusion,
            )
            filer_exclusion = add(
                tax_unit,
                period,
                [
                    "itemized_medical_expenses_excluded_premiums",
                    "itemized_medical_expenses_excluded_long_term_care_premiums",
                ],
            )
            supplied_exclusion = max_(
                0, tax_unit("itemized_medical_expenses_applied_exclusion", period)
            )
            already_excluded = min_(
                dependent_exclusion, max_(0, supplied_exclusion - filer_exclusion)
            )
            excluded_dependent_premiums = where(
                tax_unit("itemized_medical_expenses_is_schedule_a", period),
                0,
                dependent_exclusion - already_excluded,
            )
        elif not above_the_line(
            parameters, period, ["self_employed_health_insurance_ald"]
        ):
            # With the federal deduction repealed, the computed base holds the
            # filers' self-employed premiums again.
            filer_premiums = tax_unit_non_dep_add(
                tax_unit,
                period,
                [
                    "medical_expense_health_insurance_premiums",
                    "eligible_long_term_care_premiums",
                ],
            )
            deducted_filer_premiums = min_(
                filer_premiums, self_employed_medical_expense_deduction
            )
        # New Jersey includes salary-reduction cafeteria-plan premiums in
        # taxable wages (TB-39(R)), so the filers' own payroll premiums also
        # qualify. The separate payroll input is disjoint from the after-tax
        # premium inputs and, like them, sits on the person who paid.
        filer_payroll_premiums = tax_unit_non_dep_sum(
            "pre_tax_health_insurance_premiums", tax_unit, period
        )
        medical_expenses = (
            tax_unit("itemized_medical_expenses", period)
            - excluded_dependent_premiums
            - deducted_filer_premiums
            + filer_payroll_premiums
        )
        agi = tax_unit("nj_agi", period)
        floor = p.rate * agi
        applicable_medical_expenses = max_(0, medical_expenses - floor)
        return self_employed_medical_expense_deduction + applicable_medical_expenses
