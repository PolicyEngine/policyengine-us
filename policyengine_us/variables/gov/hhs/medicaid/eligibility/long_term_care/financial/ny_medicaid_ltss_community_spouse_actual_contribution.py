from policyengine_us.model_api import *


class ny_medicaid_ltss_community_spouse_actual_contribution(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    default_value = 0
    label = "New York Medicaid LTSS community spouse actual monthly contribution"
    documentation = (
        "Actual monthly income contributed by a community spouse to a New York "
        "institutional applicant during an entry/partial month or temporary "
        "stay (18 NYCRR § 360-4.10(b)(3))."
    )
    reference = ("https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.10",)

    def formula(person, period, parameters):
        return person.empty_array()
