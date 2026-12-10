from policyengine_us.model_api import *


class ne_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Nebraska Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.NE
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=48-627.01",
        "https://dol.nebraska.gov/UIBenefits/Claims/FAQ/Eligibility",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ne.dol.unemployment_insurance.eligibility
        base = person("ne_ui_base_period_wages", period)
        high = person("ne_ui_high_quarter_wages", period)
        second = person("ne_ui_second_high_quarter_wages", period)
        quarters = person("ne_ui_quarters_with_wages", period)
        prior_wba = person("ne_ui_previous_weekly_benefit_amount", period)
        requalifying_wages = person("ne_ui_wages_since_previous_claim", period)
        wage_tests = (
            (base >= p.min_base_period_wages)
            & (high >= p.min_high_quarter_wages)
            & (second >= p.min_second_quarter_wages)
            & (quarters >= p.min_quarters_with_wages)
        )
        requalified = requalifying_wages >= p.requalification_multiplier * prior_wba
        return wage_tests & requalified
