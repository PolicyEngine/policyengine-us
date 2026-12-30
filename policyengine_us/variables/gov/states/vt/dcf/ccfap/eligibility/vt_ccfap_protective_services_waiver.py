from policyengine_us.model_api import *


class vt_ccfap_protective_services_waiver(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Vermont CCFAP Protective Services waiver for this child"
    reference = (
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1105-Asset-Limit.pdf#page=2",
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1110-Income-Eligibility-and-Household-Size.pdf#page=11",
    )

    def formula_2024_10_01(person, period):
        # Include the month of the October 7 start. An entry for an adult
        # cannot exempt the family or waive a sibling's asset test.
        authorized = person("vt_ccfap_has_protective_services_authorization", period)
        return authorized & person("vt_ccfap_child_before_assets", period)
