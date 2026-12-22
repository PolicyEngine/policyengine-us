from policyengine_us.model_api import *


class vt_ccfap_asset_eligible_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Meets the Vermont CCFAP asset test for a child"
    documentation = (
        "The October 2024 model month includes the waiver effective October 7, 2024."
    )
    reference = "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1105-Asset-Limit.pdf#page=2"

    def formula(person, period):
        return person.spm_unit("is_ccdf_asset_eligible", period.this_year)

    def formula_2024_10_01(person, period):
        # October is the first model month covered by the October 7 waiver.
        return vt_ccfap_asset_eligible_child.formula(person, period) | person(
            "vt_ccfap_has_protective_services_authorization", period
        )
