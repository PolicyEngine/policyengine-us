from policyengine_us.model_api import *


class nv_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Nevada TANF eligible"
    definition_period = MONTH
    reference = "https://dss.nv.gov/TANF/TANF_FAQ/"
    defined_for = StateCode.NV

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("nv_tanf_demographic_eligible", period)

        # The size-one table minimum cannot qualify an otherwise ineligible unit.
        immigration_eligible = spm_unit.any(
            spm_unit.members("nv_tanf_meets_immigration_requirement", period)
        )

        # Must meet income eligibility
        income_eligible = spm_unit("nv_tanf_income_eligible", period)

        # Must meet resource eligibility ($10,000 limit)
        resource_eligible = spm_unit("nv_tanf_resources_eligible", period)

        return (
            demographic_eligible
            & immigration_eligible
            & income_eligible
            & resource_eligible
        )
