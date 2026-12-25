from policyengine_us.model_api import *


class me_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Maine TANF assistance unit member"
    definition_period = MONTH
    # 10-144 C.M.R. Ch. 331, Ch. II, Section F(1)(a), PDF pages 33-34
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=33"
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        # A person may not receive both TANF and SSI for the same month.
        # Reported receipt also counts, covering people the model computes
        # as $0.
        return ~((person("ssi", period) > 0) | person("receives_ssi", period))
