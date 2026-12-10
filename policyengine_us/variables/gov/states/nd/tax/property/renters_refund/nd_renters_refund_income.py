from policyengine_us.model_api import *


class nd_renters_refund_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "North Dakota Renter's Refund income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://ndlegis.gov/cencode/t57c02.pdf#page=16",
        "https://www.tax.nd.gov/sites/www/files/documents/guidelines/homestead-veterans-renters/credits-for-nd-homeowners-renters-guideline.pdf#page=2",
    )
    defined_for = StateCode.ND

    documentation = (
        "Renter refund income after unreimbursed medical costs actually paid. "
        "The paid-cost base restores the self-employed premiums excluded from "
        "the federal subtotal: by the federal formula, or as supplied with a "
        "caller's subtotal in itemized_medical_expenses_applied_exclusion. For "
        "a caller-supplied subtotal without that amount no exclusion is "
        "inferred, even when components are supplied. Premium inputs use payer "
        "attribution: each person reports premiums that person paid, including "
        "family coverage regardless of whom it covers. The federal subtotal "
        "excludes medical expenses paid by dependents. NDCC 57-02-08.1(5)(c) "
        "also takes out the applicant's dependents' payments, so the formula "
        "restores them when the subtotal is calculated or when the caller marks "
        "a supplied subtotal with itemized_medical_expenses_is_schedule_a. "
        "A supplied subtotal defaults to gross paid costs including medical "
        "expenses the applicant's dependents paid."
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nd.tax.property.renters_refund
        # NDCC 57-02-08.1(5)(c) excludes income excluded by federal or state
        # law. market_income includes wages before payroll deductions, so
        # subtract the separate pretax premium input once from this base.
        # These premiums are disjoint from itemized_medical_expenses,
        # whose medical definition follows state income tax law.
        excluded_premiums = add(tax_unit, period, ["pre_tax_health_insurance_premiums"])
        # Restore premiums excluded from the federal subtotal (computed, or
        # supplied with a caller's subtotal).
        medical_expenses = add(
            tax_unit,
            period,
            [
                "itemized_medical_expenses",
                "itemized_medical_expenses_applied_exclusion",
            ],
        )
        # NDCC 57-02-08.1(5)(c) takes out medical expenses "paid during the
        # year by the applicant or the applicant's dependent". The federal
        # subtotal leaves out the dependents' payments. A supplied gross
        # subtotal already includes them.
        person = tax_unit.members
        dependent_premiums = tax_unit.sum(
            person("medical_expense_health_insurance_premiums", period)
            * person("is_tax_unit_dependent", period)
        )
        dependent_expenses = dependent_premiums + tax_unit(
            "tax_unit_dependent_paid_other_medical_expenses", period
        )
        if has_input_for_period(
            tax_unit.simulation, "itemized_medical_expenses", period
        ):
            dependent_expenses = dependent_expenses * tax_unit(
                "itemized_medical_expenses_is_schedule_a", period
            )
        medical_expenses = medical_expenses + dependent_expenses
        return max_(
            add(tax_unit, period, p.income_sources)
            - excluded_premiums
            - medical_expenses,
            0,
        )
