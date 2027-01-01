from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    counted_people,
)


class ma_eaedc_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Massachusetts EAEDC dependent care deduction"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-275"  # (A)
    )
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        deduction = person("ma_eaedc_dependent_care_deduction_person", period)
        return spm_unit.sum(where(counted_people(person, period), deduction, 0))
