from policyengine_us.model_api import *


class me_tanf_immigration_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Maine TANF immigration requirement"
    definition_period = MONTH
    reference = (
        "https://legislature.maine.gov/statutes/22/title22sec3762.pdf",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=22",
    )
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        return person("is_citizen_or_legal_immigrant", period.this_year)

    def formula_2019_10_01(person, period, parameters):
        year = period.this_year
        eligible = person("is_citizen_or_legal_immigrant", year)
        p = parameters(period).gov.states.me.dhhs.tanf
        status = person("immigration_status", year).decode_to_str()
        state_funded = np.isin(status, p.state_funded_immigration_statuses)
        if not np.any(state_funded):
            return eligible
        # No positive earnings proxies for waiting for work or a permit.
        hardship = (
            (person("tanf_gross_earned_income", period) <= 0)
            | person("is_ssi_aged_blind_disabled", year)
            | person.spm_unit.any(person("is_experiencing_domestic_violence", year))
        )
        return eligible | (state_funded & hardship)
