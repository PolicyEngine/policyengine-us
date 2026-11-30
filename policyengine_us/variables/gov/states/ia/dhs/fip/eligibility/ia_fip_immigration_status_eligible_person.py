from policyengine_us.model_api import *


class ia_fip_immigration_status_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Meets Iowa FIP immigration status requirements"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=9",
        "https://www.legis.iowa.gov/docs/iac/rule/441.40.21.pdf#page=2",
    )

    def formula_2025_07_01(person, period, parameters):
        status = person("immigration_status", period.this_year)
        is_citizen = status == status.possible_values.CITIZEN
        is_qualified = person("is_citizen_or_legal_immigrant", period.this_year)
        p = parameters(period).gov
        bar_exempt = np.isin(
            status.decode_to_str(), p.states.ia.dhs.fip.bar_exempt_immigration_statuses
        )
        years_in_us = person("years_since_us_entry", period.this_year)
        waited = years_in_us >= p.hhs.tanf.five_year_bar_years
        return is_citizen | (is_qualified & (bar_exempt | waited))
