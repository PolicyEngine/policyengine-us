from policyengine_us.model_api import *


class hi_tanf_pregnancy_only(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Hawaii TANF pregnancy-only assistance unit"
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=18",
    )
    defined_for = StateCode.HI

    def formula_2009_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        return spm_unit.any(
            person("hi_tanf_pregnant_applicant", period)
        ) & ~spm_unit.any(person("hi_tanf_child_eligible", period))
