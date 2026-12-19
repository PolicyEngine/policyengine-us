from policyengine_us.model_api import *


class ct_msp_qi_only_resource_waiver_applies(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.CT
    label = "Connecticut QI-only resource waiver applies"
    reference = "https://www.cga.ct.gov/2011/rrdata/rr/2011RR-2011-0007-R00.pdf#page=8"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.dss.msp
        if not p.qi_only_resource_waiver:
            return False
        return ~person("msp_asset_eligible", period)
