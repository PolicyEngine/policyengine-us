from policyengine_us.model_api import *


class wy_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Wyoming Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.WY
    reference = (
        "https://wyoleg.gov/statutes/compress/title27.pdf#page=39",
        "https://wyoleg.gov/InterimCommittee/2025/10-202510166-05DWSMemoandAttachments.pdf#page=3",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wy.dws.unemployment_insurance.eligibility
        base_period_wages = max_(person("wy_ui_base_period_wages", period), 0)
        high_quarter_wages = max_(person("wy_ui_high_quarter_wages", period), 0)
        statewide_average_annual_wage = max_(
            person("wy_ui_statewide_average_annual_wage", period), 0
        )
        qualifying_wage_floor = (
            np.floor(
                statewide_average_annual_wage
                * p.base_period_wage_rate
                / p.wage_floor_rounding
            )
            * p.wage_floor_rounding
        )
        meets_wage_floor = base_period_wages >= qualifying_wage_floor
        meets_high_quarter_test = (
            base_period_wages >= high_quarter_wages * p.high_quarter_multiplier
        )
        meets_quarters_test = (
            person("wy_ui_quarters_with_wages", period) >= p.min_quarters
        )
        received_prior_benefits = person(
            "wy_ui_received_benefits_in_prior_benefit_year", period
        )
        requalification_wages = person("wy_ui_wages_since_prior_benefit_year", period)
        weekly_benefit_amount = person("wy_ui_weekly_benefit_amount", period)
        meets_requalification_test = (~received_prior_benefits) | (
            requalification_wages
            >= weekly_benefit_amount * p.requalification_wba_multiplier
        )
        return (
            meets_wage_floor
            & meets_high_quarter_test
            & meets_quarters_test
            & meets_requalification_test
        )
