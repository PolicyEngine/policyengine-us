from policyengine_us.model_api import *


class sc_ccap_meets_minimum_care_hours(Variable):
    value_type = bool
    entity = Person
    label = "Meets the minimum child care hours for the South Carolina CCAP standard pathway"
    definition_period = MONTH
    defined_for = StateCode.SC
    reference = (
        "https://scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=89",
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=94",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sc.dss.ccap.eligibility
        hours = person("sc_ccap_weekly_care_hours", period)
        # As in the time category, zero hours mean that the hours are unknown,
        # and an unknown schedule does not fail the minimum.
        return (hours == 0) | (hours >= p.minimum_care_hours)
