from policyengine_us.model_api import *


class tx_tanf_immigration_disqualified_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Parent disqualified from Texas TANF because of immigration status"
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-201",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-409",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1360-determining-countable-income-special-household-situations",
    )
    defined_for = StateCode.TX

    def formula(person, period, parameters):
        is_parent = person("is_tax_unit_head_or_spouse", period)
        eligible_status = person("is_citizen_or_legal_immigrant", period.this_year)
        return is_parent & ~eligible_status
