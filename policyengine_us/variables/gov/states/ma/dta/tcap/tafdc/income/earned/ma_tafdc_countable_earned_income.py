from policyengine_us.model_api import *


class ma_tafdc_countable_earned_income(Variable):
    value_type = float
    unit = USD
    entity = Person
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) countable earned income"
    definition_period = MONTH
    reference = "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-281"  # (A)&(B)
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        # Keep the annual disregard calculation, then include its monthly
        # share only in months when the person belongs to the unit.
        year = period.this_year
        p = parameters(year).gov.states.ma.dta.tcap.tafdc.earned_income_disregard
        total_earned_income = person("ma_tcap_gross_earned_income", year)
        # fully disregard for 6 months
        full_disregard_eligible = person(
            "ma_tafdc_full_earned_income_disregard_eligible", year
        )
        full_disregard = (
            total_earned_income - total_earned_income * p.full_disregard.percentage
        ) * p.full_disregard.applicable_months
        remaining_months = MONTHS_IN_YEAR - p.full_disregard.applicable_months
        # The partially disregarded earned income is either applied for 6 months if the unit received
        # the full disregard or for the entire year if the unit did not receive the full disregard.
        partially_disregarded_income = (
            person("ma_tafdc_partially_disregarded_earned_income", year)
            / MONTHS_IN_YEAR
        )
        last_6_months = partially_disregarded_income * remaining_months
        first_6_months = where(
            full_disregard_eligible,
            full_disregard,
            partially_disregarded_income * p.full_disregard.applicable_months,
        )
        member = person("ma_tafdc_assistance_unit_member", period)
        return where(member, (first_6_months + last_6_months) / MONTHS_IN_YEAR, 0)
