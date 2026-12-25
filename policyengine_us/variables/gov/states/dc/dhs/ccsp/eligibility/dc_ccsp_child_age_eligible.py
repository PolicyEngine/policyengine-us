from policyengine_us.model_api import *


class dc_ccsp_child_age_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets the DC Child Care Subsidy Program child age limit"
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = (
        # PDF pages 8, 30, 37
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=8",
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/CCDF%20FFY%202025-2027%20For%20District%20of%20Columbia.pdf#page=18",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.dhs.ccsp
        age = person("age_in_month", period)
        is_disabled = person("is_disabled", period)
        court_supervision = (
            person("is_under_court_supervision", period.this_year)
            & p.eligibility.court_supervision_extension
        )
        initial_age_limit = where(
            is_disabled | court_supervision,
            p.age_threshold.disabled_child,
            p.age_threshold.child,
        )
        in_approved_period = person("dc_ccsp_child_in_approved_period", period)
        continues = (
            p.eligibility.continues_at_child_age_limit
            & in_approved_period
            & (is_disabled | ~court_supervision)
        )
        # The DC manual ends continued eligibility at 14, or 20 with a disability.
        return age < initial_age_limit + continues
