from policyengine_us.model_api import *


class is_aca_ptc_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Person is eligible for ACA premium tax credit and pays ACA premium due to immigration status"
    definition_period = YEAR
    documentation = (
        "Evaluates ACA immigration-status eligibility under the rules in effect "
        "at the start of the annual calculation period. Through 2026, this "
        "uses the Marketplace lawful presence rules. From 2027, Public Law "
        "119-21 section 71301 limits credit eligibility to citizens, permanent "
        "residents, Cuban or Haitian entrants, and Compact residents."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-2025-06-25/pdf/2025-11606.pdf#page=120",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title26-vol1/pdf/CFR-2025-title26-vol1-sec1-36B-1.pdf",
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
        return ~ineligible_immigration_status & person(
            "meets_aca_pending_asylum_requirements", period
        )

    def formula_2027(person, period, parameters):
        p = parameters(period).gov.aca
        status = person("immigration_status", period).decode_to_str()
        return np.isin(status, p.eligible_immigration_statuses)
