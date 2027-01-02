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
        # Spreading the disregard evenly over the year gives the same annual
        # result as six full and six partial months only when earnings and
        # deductions are constant. An entry for ma_tafdc_full_disregard_months
        # replaces the default six months, up to the statutory limit.
        p = parameters(period).gov.states.ma.dta.tcap.tafdc.earned_income_disregard
        total_earned_income = person("ma_tcap_gross_earned_income", period)
        full_disregard_eligible = person(
            "ma_tafdc_full_earned_income_disregard_eligible", period.this_year
        )
        partially_disregarded_income = person(
            "ma_tafdc_partially_disregarded_earned_income", period
        )
        months = person("ma_tafdc_full_disregard_months", period.this_year)
        duration = p.full_disregard.applicable_months
        available = where(months < 0, duration, min_(months, duration))
        full_disregard_share = available / MONTHS_IN_YEAR
        # Under 704.281(A), a partner first included through the sibling
        # starts the disregard on joining. Keep the annual convention for
        # parents whose income was already subject to deeming.
        excluded = "ma_tafdc_excluded_from_teen_parent_unit"
        if period.start.year >= 2022 and period.start.month > 1:
            year = period.this_year
            joining = (
                person(excluded, year.first_month)
                & ~person(excluded, period)
                & ~person("ma_tafdc_teen_parent_deeming_parent", year)
                & person.spm_unit.any(person("ma_tafdc_teen_parent_sibling", year))
            )
            if joining.any():
                elapsed = period.this_year.get_subperiods(MONTH)[: period.start.month]
                included = [
                    ~person(excluded, month)
                    & (person("ma_tcap_gross_earned_income", month) > 0)
                    for month in elapsed
                ]
                included_months = np.count_nonzero(included, axis=0)
                full_disregard_share = where(
                    joining, included_months <= available, full_disregard_share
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
