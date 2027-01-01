from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.tafdc.income.deductions.ma_tafdc_dependent_care_payer import (
    care_payers,
)
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    get_minors_childcare_charge,
)


class ma_tafdc_dependent_care_deduction_person(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) dependent care deduction for each person"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-275"  # (A)
    )
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        dependent = person("ma_tafdc_eligible_dependent", period)
        # Per 106 CMR 704.275(A), the deduction also covers an
        # incapacitated individual requiring care, at the age-two-or-older
        # tier.
        incapacitated_adult = person("is_adult", period.this_year) & person(
            "is_incapable_of_self_care", period.this_year
        )
        # Per 106 CMR 704.275(A), "The dependent child or incapacitated
        # individual must be a member of the assistance unit." A teen parent's
        # parents and their other dependents are not in the teen parent's own
        # unit (106 CMR 704.236 and 704.320(B)(1)), so their care is not
        # deducted and their hours do not set the cap.
        excluded = person("ma_tafdc_excluded_from_teen_parent_unit", period)
        hours = person("weekly_hours_worked_before_lsr", period.this_year)
        unit = person.spm_unit
        p = parameters(period).gov.states.ma.dta.tcap.deductions.dependent_care_expenses
        weekly_hours = unit.sum(hours * ~excluded)
        # Before TAFDC coverage starts in 2015, payer selection can require
        # unavailable roomer expense rates. Keep the combined hours then.
        if period.start.year >= 2015:
            payer = care_payers(person, period)
            # Both schedules have the same hour thresholds.
            band = p.amount.younger.calc(hours)
            # 106 CMR 704.275(A) starts at one hour. Zero is the default
            # for missing hours. Use combined hours if a payer's hours are
            # missing, payers fall in different bands or no payer is known.
            uncertain = unit.any(
                payer & ((hours <= 0) | (band != unit.max(band * payer)))
            ) | ~unit.any(payer)
            weekly_hours = where(uncertain, weekly_hours, unit.max(hours * payer))
        age = person("age_in_month", period)
        young_child = age < p.young_child_age_threshold
        amount = where(
            young_child,
            p.amount.younger.calc(weekly_hours),
            p.amount.older.calc(weekly_hours),
        )
        care_recipient = (dependent | incapacitated_adult) & ~excluded
        total_amount = amount * care_recipient
        care_expenses = get_minors_childcare_charge(person, period) + person(
            "care_expenses", period
        )
        return min_(total_amount, care_expenses)
