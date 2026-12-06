from policyengine_us.model_api import *


class nc_tanf_immigration_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = True
    label = "Meets immigration requirements for North Carolina Work First"
    reference = (
        "https://www.ncdhhs.gov/efs-wf-06-2025a2/open#page=14",
        "https://policies.ncdhhs.gov/wp-content/uploads/wf111.pdf#page=14",
        # PDF pages 160-162, 170
        "https://www.govinfo.gov/content/pkg/PLAW-104publ193/pdf/PLAW-104publ193.pdf#page=160",
    )
    defined_for = StateCode.NC

    def formula_1996_08_22(person, period, parameters):
        status = person("immigration_status", period)
        citizen = status == status.possible_values.CITIZEN
        qualified = person("is_citizen_or_legal_immigrant", period)
        exempt = person("nc_tanf_five_year_bar_exempt", period)
        years = person("years_since_us_entry", period)
        minimum_years = parameters(period).gov.hhs.tanf.five_year_bar_years
        return citizen | (qualified & (exempt | (years >= minimum_years)))
