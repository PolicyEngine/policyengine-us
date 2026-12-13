from policyengine_us.model_api import *


class ar_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Arkansas Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.AR
    reference = (
        "https://arkleg.state.ar.us/Home/FTPDocument?path=%2FACTS%2F2023R%2FPublic%2FACT587.pdf#page=4",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.dws.unemployment_insurance.eligibility
        quarters = person("ar_ui_quarters_with_wages", period)
        base_period_wages = person("ar_ui_base_period_wages", period)
        weekly_benefit_amount = person("ar_ui_weekly_benefit_amount", period)
        meets_base_period_tests = (quarters >= p.min_quarters_with_wages) & (
            base_period_wages >= p.wba_multiple * weekly_benefit_amount
        )
        succeeding_claim = person("ar_ui_is_succeeding_benefit_year_claim", period)
        wages_since_previous_claim = person("ar_ui_wages_since_previous_claim", period)
        meets_requalifying_wages_test = wages_since_previous_claim >= (
            p.requalifying_wba_multiple * weekly_benefit_amount
        )
        return meets_base_period_tests & (
            ~succeeding_claim | meets_requalifying_wages_test
        )
