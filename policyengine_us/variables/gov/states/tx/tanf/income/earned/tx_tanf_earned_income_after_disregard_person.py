from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.tanf.income.earned.tx_tanf_disregard_used_this_month import (
    own_latest_entry,
)


class tx_tanf_earned_income_after_disregard_person(Variable):
    value_type = float
    entity = Person
    label = "Texas TANF earned income after disregards (person)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1420-types-deductions",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-409",
    )
    defined_for = StateCode.TX

    def formula(person, period, parameters):
        # Get gross earned income. § 372.403 leaves out adults outside the group.
        gross_earned = person("tx_tanf_gross_earned_income", period) * ~person(
            "tx_tanf_outside_adult", period
        )
        p = parameters(period).gov.states.tx.tanf.income

        is_continuing_recipient = person.spm_unit(
            "tx_tanf_is_continuing_recipient", period
        )
        if period.start.date >= date(2026, 10, 1):
            # Core divides float32 annual wages by 12 before the deduction.
            # Restore annual cents only when they reproduce that monthly input.
            # Keep the division and subsequent subtraction in double precision.
            annual = np.round(gross_earned.astype(float) * MONTHS_IN_YEAR, 2)
            monthly = annual.astype(gross_earned.dtype) / MONTHS_IN_YEAR
            gross_earned = where(
                is_continuing_recipient & (monthly == gross_earned),
                annual / MONTHS_IN_YEAR,
                gross_earned,
            )

        # Step 1: Subtract work expense deduction ($120, not to exceed earnings)
        work_expense = min_(p.deductions.work_expense, gross_earned)
        after_work_expense = max_(gross_earned - work_expense, 0)

        # For applicants (not enrolled): 1/3 disregard
        applicant_disregard = after_work_expense * p.disregards.applicant_fraction

        # A-1425.3 limits paid uses by worker, independently of the
        # household's Part B status under A-1341.
        recipient_disregard = min_(
            after_work_expense * p.disregards.continuing_recipient_rate,
            p.disregards.continuing_recipient_cap,
        )
        if period.start.date >= date(2026, 10, 1):
            used = person("tx_tanf_disregard_months_used", period)
            unavailable = person("tx_tanf_disregard_unavailable", period)
            exhausted = used >= p.disregards.continuing_recipient_months
            recipient_disregard = where(unavailable | exhausted, 0, recipient_disregard)

        used_this_month = person("tx_tanf_disregard_used_this_month", period)
        disregard = where(
            is_continuing_recipient | used_this_month,
            recipient_disregard,
            applicant_disregard,
        )
        if used_this_month.any():
            # A-1425.2 allows the third only in Part A of the need test. In a
            # month that a worker's count shows as paid, another worker of the
            # unit who declined or used up the 90% deduction has neither.
            barred = own_latest_entry(
                person, "tx_tanf_disregard_unavailable", period
            ) | (
                own_latest_entry(person, "tx_tanf_disregard_months_used", period)
                >= p.disregards.continuing_recipient_months
            )
            paid = person.spm_unit.any(used_this_month) & ~is_continuing_recipient
            disregard = where(barred & paid, 0, disregard)

        return max_(after_work_expense - disregard, 0)
