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
        # This variable is used for the TAFDC benefit amount calculation.
        # Earned income is fully disregarded for six months. PolicyEngine does
        # not track which months those are, so each month counts the share of
        # the year outside them: over a year this equals six fully disregarded
        # months and six partially disregarded ones, and each month uses that
        # month's earnings and deductions.
        p = parameters(period).gov.states.ma.dta.tcap.tafdc.earned_income_disregard
        total_earned_income = person("ma_tcap_gross_earned_income", period)
        full_disregard_eligible = person(
            "ma_tafdc_full_earned_income_disregard_eligible", period.this_year
        )
        partially_disregarded_income = person(
            "ma_tafdc_partially_disregarded_earned_income", period
        )
        full_disregard_share = p.full_disregard.applicable_months / MONTHS_IN_YEAR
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
        # An unrelated child isn't in the unit (106 CMR 704.305(A)(1)), nor are the
        # people whom a teen parent's own unit leaves out (704.236).
        in_unit = person("ma_tafdc_assistance_unit_member", period) & ~person(
            "ma_tafdc_excluded_from_teen_parent_unit", period
        )
        return countable_earned_income * in_unit
