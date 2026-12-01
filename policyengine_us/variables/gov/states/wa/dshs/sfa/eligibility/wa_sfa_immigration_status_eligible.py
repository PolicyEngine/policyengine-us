from policyengine_us.model_api import *


class wa_sfa_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Washington State Family Assistance immigration status eligible"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-400-0010",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-424-0001",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-424-0015",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-468-0005",
    )

    def formula(person, period, parameters):
        is_qualified = person("is_citizen_or_legal_immigrant", period.this_year)
        status = person("immigration_status", period.this_year)
        p = parameters(period).gov.states.wa.dshs.sfa
        # The household's state code represents Washington residency.
        is_eligible_nonqualified = np.isin(
            status.decode_to_str(), p.nonqualified_immigration_statuses
        )
        tanf_immigration_eligible = person(
            "wa_tanf_immigration_status_eligible", period
        )
        return (is_qualified | is_eligible_nonqualified) & ~tanf_immigration_eligible
