from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.ma.dta.tcap.tafdc.income.earned.ma_tafdc_partially_disregarded_earned_income import (
    gross_earnings,
)


def on_aid(person, period):
    unit = person.spm_unit.reference_entity
    return unit.project(
        where(
            reported(unit, "is_tanf_enrolled", period),
            unit("is_tanf_enrolled", period),
            unit("receives_tanf", period),
        )
    )


class ma_tafdc_countable_earned_income(Variable):
    value_type = float
    unit = USD
    entity = Person
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) countable earned income"
    definition_period = MONTH
    reference = "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-281"  # (A)&(B)
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap.tafdc.earned_income_disregard
        total_earned_income = gross_earnings(person, period, parameters)
        full_disregard_eligible = person(
            "ma_tafdc_full_earned_income_disregard_eligible", period.this_year
        )
        partially_disregarded_income = person(
            "ma_tafdc_partially_disregarded_earned_income", period
        )
        months = person("ma_tafdc_full_disregard_months", period.this_year)
        duration = p.full_disregard.applicable_months
        enrolled = on_aid(person, period)
        # Do not assume unused months when only the client test admits a family.
        above_standard = person.spm_unit(
            "ma_tafdc_applicable_income_for_financial_eligibility", period
        ) > person.spm_unit("ma_tafdc_payment_standard", period)
        # 704.281(A) preserves the balance through breaks in employment.
        paid = enrolled & (total_earned_income > 0)
        used = np.zeros(person.count, dtype=int)
        if np.any(paid & (months > 0)):
            for offset in range(1, period.start.month):
                prior = period.offset(-offset)
                used += on_aid(person, prior) & (
                    gross_earnings(person, prior, parameters) > 0
                )
        # Without any month on aid, spread entered months over the year.
        recipient = np.zeros(person.count, dtype=bool)
        if np.any(months > 0):
            for offset in range(1 - period.start.month, 13 - period.start.month):
                recipient |= on_aid(person, period.offset(offset))
        full_disregard_share = where(
            months < 0,
            where(enrolled & above_standard, 0, duration / MONTHS_IN_YEAR),
            where(
                recipient,
                paid & (used < min_(months, duration)),
                min_(months, duration) / MONTHS_IN_YEAR,
            ),
        )
        fully_disregarded_income = total_earned_income * (
            1 - p.full_disregard.percentage
        )
        # The partially disregarded earned income applies for the remaining
        # months if the unit receives the full disregard, or for every month if
        # it does not.
        countable_earned_income = where(
            full_disregard_eligible,
            fully_disregarded_income * full_disregard_share
            + partially_disregarded_income * (1 - full_disregard_share),
            partially_disregarded_income,
        )
        # Per 106 CMR 704.236, the income of a teen parent's parents is deemed
        # to the teen parent's filing unit instead of counted directly, so this
        # is zero for a member left out of a teen parent's unit in the month.
        # It is zero as well in months when an unrelated child is outside the
        # unit.
        in_unit = person("ma_tafdc_assistance_unit_member", period) & ~person(
            "ma_tafdc_excluded_from_teen_parent_unit", period
        )
        return countable_earned_income * in_unit
