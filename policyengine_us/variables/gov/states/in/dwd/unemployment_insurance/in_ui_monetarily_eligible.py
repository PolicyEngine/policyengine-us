from policyengine_us.model_api import *


class in_ui_monetarily_eligible(Variable):
    """Base-period wage tests and repeat-claim requalification (IC 22-4-14-5)."""

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Indiana Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.IN
    reference = ("https://iga.in.gov/ic/2026/Title_22/Article_4/Chapter_14.pdf#page=6",)

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states["in"].dwd.unemployment_insurance.eligibility
        base_period_wages = person("in_ui_base_period_wages", period)
        high_quarter_wages = person("in_ui_high_quarter_wages", period)
        last_two_quarters_wages = person("in_ui_last_two_quarters_wages", period)
        prior_base_period_overlap_wages = person(
            "in_ui_prior_base_period_overlap_wages", period
        )
        new_wage_credits = base_period_wages - prior_base_period_overlap_wages
        meets_base_period_tests = (
            (base_period_wages >= p.min_base_period_wages)
            & (last_two_quarters_wages >= p.min_last_two_quarters_wages)
            & (new_wage_credits >= p.high_quarter_wage_multiplier * high_quarter_wages)
        )

        received_prior_benefits = person(
            "in_ui_received_benefits_in_prior_benefit_year", period
        )
        performed_insured_work = person(
            "in_ui_requalification_performed_insured_work", period
        )
        requalification_weeks = person("in_ui_requalification_weeks", period)
        requalification_wages = person("in_ui_requalification_wages", period)
        weekly_benefit_amount = person("in_ui_weekly_benefit_amount", period)
        requalifies = (
            performed_insured_work
            & (requalification_weeks >= p.min_requalification_weeks)
            & (
                requalification_wages
                >= p.requalification_wage_multiplier * weekly_benefit_amount
            )
        )
        return meets_base_period_tests & (~received_prior_benefits | requalifies)
