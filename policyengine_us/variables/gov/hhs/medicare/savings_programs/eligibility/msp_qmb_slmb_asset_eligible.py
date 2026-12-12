from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.ri.eohhs.msp._resources import (
    ri_msp_resource_test,
)


class msp_qmb_slmb_asset_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Meets the QMB and SLMB Medicare Savings Program resource test"
    reference = "https://rules.sos.ri.gov/regulations/part/210-40-05-1"

    def formula(person, period, parameters):
        # Preserve the common resource result and explicit input for other cases.
        general = person("msp_asset_eligible", period)
        ri = person.household("state_code", period) == StateCode.RI
        if (
            not np.any(ri)
            or not parameters(period).gov.states.ri.eohhs.msp.uses_tier_resource_deeming
        ):
            return general
        if has_input_for_period(person.simulation, "msp_asset_eligible", period):
            return general
        return where(
            ri, ri_msp_resource_test(person, period, parameters, False), general
        )
