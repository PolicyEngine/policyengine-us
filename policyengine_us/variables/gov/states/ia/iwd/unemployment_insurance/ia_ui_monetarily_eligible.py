from policyengine_us.model_api import *


class ia_ui_monetarily_eligible(Variable):
    """Monetary eligibility under Iowa Code § 96.4(4): the base-period wage
    tests of paragraph (a), and paragraph (c)'s requalifying test for a
    claimant paid in the prior benefit year, in ia_ui_meets_requalifying_test.
    """

    value_type = bool
    entity = Person
    label = "Iowa UI monetary eligibility"
    definition_period = YEAR
    defined_for = StateCode.IA
    reference = ("https://www.legis.iowa.gov/docs/code/2026/96.4.pdf",)

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ia.iwd.unemployment_insurance.eligibility
        high = person("ia_ui_high_quarter_wages", period)
        # The other-quarter minimum requires wages in a second base-period
        # quarter, so no separate count of quarters applies.
        second = person("ia_ui_second_high_quarter_wages", period)
        base = person("ia_ui_base_period_wages", period)
        return (
            (high >= p.high_quarter_minimum)
            & (second >= p.other_quarter_minimum)
            & (base >= p.base_period_high_quarter_multiplier * high)
            & person("ia_ui_meets_requalifying_test", period)
        )
