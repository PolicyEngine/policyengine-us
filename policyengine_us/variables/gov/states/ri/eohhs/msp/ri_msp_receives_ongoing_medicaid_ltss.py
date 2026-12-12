from policyengine_us.model_api import *


class ri_msp_receives_ongoing_medicaid_ltss(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.RI
    label = "Receives ongoing Medicaid long-term services and supports in Rhode Island"
    reference = "https://rules.sos.ri.gov/regulations/part/210-40-05-1"
    documentation = """
    True from the month Medicaid covers long-term services expected to last
    at least 30 days. Report this for ongoing home- and community-based
    services. A financial-screen setting alone does not establish receipt or
    expected duration. For institutional care, the setting already requires
    a qualifying stay, so reported Medicaid service receipt supplies the
    remaining condition.
    """

    def formula(person, period, parameters):
        setting = person("medicaid_ltss_setting", period)
        institutional = setting == setting.possible_values.INSTITUTIONAL
        receives_services = person(
            "receives_medicaid_long_term_care_services", period.this_year
        )
        return institutional & receives_services
