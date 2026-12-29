from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf._maine_tanf_standard import (
    maine_tanf_standard,
)


class me_tanf_standard_of_need(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF standard of need"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=4",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=10",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0500830404BOS",
    )
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        standard = maine_tanf_standard(spm_unit, period, parameters, "standard_of_need")
        pregnancy_only = spm_unit("me_tanf_pregnancy_only", period)
        schedule = parameters(period).gov.states.me.dhhs.tanf.standard_of_need
        return where(pregnancy_only, schedule.amount["1"], standard)
