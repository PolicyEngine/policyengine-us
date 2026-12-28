from policyengine_us.model_api import *


class is_aca_ptc_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Person is eligible for ACA premium tax credit and pays ACA premium due to immigration status"
    definition_period = YEAR
    documentation = (
        "Evaluates ACA immigration-status eligibility under the rules in effect "
        "at the start of the annual calculation period."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-2025-06-25/pdf/2025-11606.pdf#page=120",
        # Public Law 119-21, section 71301(a), (b) and (e), from 2027. PDF pages 251-252
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=251",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.aca
        immigration_status = person("immigration_status", period)
        immigration_status_str = immigration_status.decode_to_str()
        ineligible_immigration_status = np.isin(
            immigration_status_str, p.ineligible_immigration_statuses
        )
        # Kansas v. United States blocked the 2024 DACA rule in 19 states
        # (Marketplace Integrity and Affordability Final Rule, footnote 270).
        daca_ineligible_states = p.daca_ineligible_states
        if daca_ineligible_states:
            state_code = person.household("state_code_str", period)
            ineligible_immigration_status |= (
                immigration_status_str == "DACA"
            ) & np.isin(state_code, daca_ineligible_states)
        return ~ineligible_immigration_status
