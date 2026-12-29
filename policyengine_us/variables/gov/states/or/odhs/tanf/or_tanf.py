from policyengine_us.model_api import *


class or_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oregon Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-160-0100",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-165-0060",
    )
    defined_for = "or_tanf_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        grant = spm_unit("or_tanf_calculated_grant", period)
        return where(grant >= p.minimum_benefit, grant, 0)
