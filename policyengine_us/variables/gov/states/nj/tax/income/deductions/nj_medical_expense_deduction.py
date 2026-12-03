from policyengine_us.model_api import *


class nj_medical_expense_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey medical expense deduction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NJ
    documentation = (
        "New Jersey's separate self-employed health insurance deduction plus "
        "medical expenses above the state floor, excluding premiums already "
        "deducted separately. Worksheet F counts medical expenses the filers "
        "paid for themselves and their dependents. Premium inputs follow payer "
        "attribution: each person reports the premiums they paid, including "
        "family coverage regardless of who is covered. So the head's and "
        "spouse's premiums count, and a dependent's own premium payments, "
        "after-tax or through payroll, do not. "
        "A supplied subtotal loses the dependents' deducted premiums once: "
        "the formula takes out only those that the applied exclusion supplied "
        "with the subtotal does not already cover."
    )
    reference = (
        "https://pub.njleg.gov/bills/9899/PL99/222_.HTM",
        "https://www.nj.gov/treasury/taxation/njit13.shtml",
        "https://www.nj.gov/treasury/taxation/pdf/pubs/tb/tb39r.pdf#page=1",
        "https://www.nj.gov/treasury/taxation/pdf/current/1040i.pdf#page=25",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nj.tax.income.deductions.medical_expenses
        # The filers' own self-employed health insurance deduction. A
        # dependent's self-employment income and its deduction go on the
        # dependent's own return, as nj_agi leaves out the dependent's income.
        self_employed_medical_expense_deduction = tax_unit(
            "self_employed_health_insurance_ald", period
        )
        # C.54A:3-3 excludes premiums counted by the separate SE deduction
        # under C.54A:3-5, including a dependent's deduction on their own
        # return.
        # The computed federal base excludes dependent-paid health premiums.
        # Supplied subtotals retain the separate state medical exclusion,
        # less the dependents' premiums that the exclusion supplied with the
        # subtotal already covers: the part of that exclusion above the
        # filers' own, up to the dependents' computed exclusion.
        excluded_dependent_premiums = 0
        if has_input_for_period(
            tax_unit.simulation, "itemized_medical_expenses", period
        ):
            dependent_exclusion = tax_unit(
                "itemized_medical_expenses_excluded_dependent_premiums", period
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
            excluded_dependent_premiums = dependent_exclusion - already_excluded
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
            + filer_payroll_premiums
        )
        agi = tax_unit("nj_agi", period)
        floor = p.rate * agi
        applicable_medical_expenses = max_(0, medical_expenses - floor)
        return self_employed_medical_expense_deduction + applicable_medical_expenses
