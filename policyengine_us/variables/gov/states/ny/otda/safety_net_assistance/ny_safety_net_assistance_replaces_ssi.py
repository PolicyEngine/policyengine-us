from policyengine_us.model_api import *


class ny_safety_net_assistance_replaces_ssi(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New York Safety Net Assistance replaces SSI and its state supplement"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = "https://www.nysenate.gov/legislation/laws/SOS/158"

    def formula(spm_unit, period, parameters):
        return (spm_unit.nb_persons() == 1) & (
            spm_unit("ny_safety_net_assistance", period) > 0
        )
