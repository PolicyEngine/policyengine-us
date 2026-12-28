from policyengine_us.model_api import *


class wy_power_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Wyoming POWER assistance unit"
    definition_period = MONTH
    defined_for = StateCode.WY
    reference = "https://dfs.wyo.gov/about/policy-manuals/snap-and-power-policy-manual/"

    def formula(person, period, parameters):
        # Section 507 excludes SSI recipients and their income.
        return person("ssi", period) <= 0
