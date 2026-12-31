from policyengine_us.model_api import *


class ga_tanf_has_work_vehicle(Variable):
    value_type = bool
    entity = SPMUnit
    label = (
        "Georgia TANF assistance unit has a vehicle qualifying for the work exclusion"
    )
    documentation = (
        "Use the unit's available share under section 1505, including deemed "
        "resources. For continuing recipients omit newly acquired vehicles "
        "until the following month. Exclude disability adaptations. "
        "Set this to true if the assistance unit has a vehicle qualifying "
        "for the work exclusion even though its available equity is zero."
    )
    definition_period = MONTH
    reference = "https://pamms.dhs.ga.gov/dfcs/tanf/1515/#exclusions"
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        return spm_unit("ga_tanf_largest_work_vehicle_equity", period) > 0
