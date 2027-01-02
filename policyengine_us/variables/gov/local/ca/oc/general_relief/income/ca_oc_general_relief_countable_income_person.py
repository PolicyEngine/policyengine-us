from policyengine_us.model_api import *


class ca_oc_general_relief_countable_income_person(Variable):
    value_type = float
    entity = Person
    label = "Orange County General Relief countable income per person"
    unit = USD
    definition_period = MONTH
    defined_for = "in_oc"
    # Sections 70.2.a(1), .o(4), and .p(1): PDF pages 1, 4.
    reference = (
        "https://www.ssa.ocgov.com/sites/ssa/files/2025-03/Income.pdf#page=1",
        "https://www.ssa.ocgov.com/sites/ssa/files/2025-03/Income.pdf#page=4",
    )

    def formula(person, period, parameters):
        # NOTE: Section 70.2.p also allows mandatory federal/state income tax
        # withheld from unearned income as a deduction; we don't track that at
        # the moment (negligible for the very-low-income General Relief
        # population).
        countable_income = add(
            person,
            period,
            [
                "ca_oc_general_relief_countable_earned_income",
                "ca_oc_general_relief_gross_unearned_income",
            ],
        )
        # Section 70.2.o(4) and .p(1) allow medical insurance payments;
        # 70.2.a(1) counts earnings diverted to a third party as gross income.
        # Employee pretax premiums therefore remain deductible here.
        deductions = add(
            person,
            period,
            [
                "health_insurance_premiums",
                "pre_tax_health_insurance_premiums",
                "child_support_expense",
                "alimony_expense",
            ],
        )
        # People may enter their premiums in parts instead of as one total. The
        # other premiums are a part of the premiums without Medicare Part B, so
        # the higher of the two counts, once. A nonzero total replaces the parts.
        insurance = max_(
            person("health_insurance_premiums_without_medicare_part_b", period),
            person("other_health_insurance_premiums", period),
        )
        part_b = person("medicare_part_b_premiums_reported", period)
        parts = max_(insurance, 0) + max_(part_b, 0)
        no_total = person("health_insurance_premiums", period) == 0
        # The page with 70.2.o and .p is in effect from February 2022.
        parts = parts * (no_total & (period.start >= (2022, 2, 1)))
        receives_other_cash_assistance = person(
            "ca_oc_general_relief_receives_other_cash_assistance",
            period,
        )
        return where(
            receives_other_cash_assistance,
            0,
            max_(countable_income - deductions - parts, 0),
        )
