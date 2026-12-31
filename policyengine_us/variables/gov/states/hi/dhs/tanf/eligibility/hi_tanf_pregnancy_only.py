from policyengine_us.model_api import *


class hi_tanf_pregnancy_only(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Hawaii TANF unit that qualifies only through a pregnancy"
    definition_period = MONTH
    # HAR 17-656.1-15(e)
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=18"
    )
    defined_for = StateCode.HI

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        pregnant = spm_unit.any(person("hi_tanf_pregnant_applicant", period))
        child = spm_unit.any(person("hi_tanf_child_eligible", period))
        return pregnant & ~child
