from policyengine_us.model_api import *


class nj_unemployment_insurance(Variable):
    value_type = float
    entity = Person
    label = "New Jersey unemployment insurance"
    unit = USD
    documentation = (
        "Annualized New Jersey unemployment insurance benefit amount. "
        "Within-year dynamics are approximated through weeks_claimed and "
        "weekly claiming inputs rather than modeled week by week. New Jersey "
        "limits the dollar total of benefits in a benefit year, not the "
        "number of weeks paid, so a partially unemployed claimant keeps "
        "drawing reduced payments past 26 weeks until the maximum benefit "
        "amount is used up or the 364-day benefit year ends."
    )
    definition_period = YEAR
    reference = (
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=12",
        "https://www.nj.gov/labor/myunemployment/before/about/calculator/",
        "https://www.nj.gov/labor/myunemployment/help/faqs/reducebenefits.shtml",
    )
    defined_for = "nj_unemployment_insurance_eligible"

    def formula(person, period, parameters):
        weekly_benefit = person("nj_unemployment_insurance_weekly_benefit", period)
        weekly_gross_wages = person(
            "nj_unemployment_insurance_weekly_gross_wages", period
        )
        weeks_claimed = person("nj_unemployment_insurance_weeks_claimed", period)
        working_less_than_full_time = person(
            "nj_unemployment_insurance_working_less_than_full_time", period
        )
        maximum_benefit_amount = person(
            "nj_unemployment_insurance_maximum_benefit_amount", period
        )
        p = parameters(period).gov.states.nj.dol.unemployment_insurance
        # N.J.S.A. 43:21-3(d) caps the total amount of benefits in a benefit
        # year, not the count of weeks paid. Weeks are limited only by the
        # 364-day benefit year (N.J.S.A. 43:21-19(d)). New Jersey has no
        # unpaid waiting week for benefit years from January 1, 2002
        # (N.J.S.A. 43:21-4(d)).
        paid_weeks = min_(weeks_claimed, p.benefit_year_weeks)
        partial_benefit_disregard = max_(
            np.floor(weekly_benefit * (p.partial_benefit_rate_multiplier - 1)),
            p.min_partial_benefit_disregard,
        )
        reduced_weekly_benefit = min_(
            weekly_benefit,
            np.floor(
                max_(
                    0,
                    weekly_benefit
                    + partial_benefit_disregard
                    - np.floor(weekly_gross_wages),
                )
            ),
        )
        payable_weekly_benefit = where(
            weekly_gross_wages > 0,
            where(working_less_than_full_time, reduced_weekly_benefit, 0),
            weekly_benefit,
        )
        # The final payment is whatever balance remains (N.J.S.A. 43:21-3(b)).
        return min_(payable_weekly_benefit * paid_weeks, maximum_benefit_amount)
