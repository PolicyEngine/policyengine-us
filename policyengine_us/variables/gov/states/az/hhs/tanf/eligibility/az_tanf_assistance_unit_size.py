from policyengine_us.model_api import *


class az_tanf_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Arizona TANF assistance unit size"
    definition_period = YEAR
    reference = (
        "https://www.azleg.gov/ars/46/00292.htm",
        "https://apps.azsos.gov/public_services/Title_06/6-12.pdf#page=34",
    )
    defined_for = StateCode.AZ

    def formula(spm_unit, period, parameters):
        applicants = spm_unit.members("az_tanf_child_only_applicant", period)
        children = spm_unit.sum(applicants)
        return where(children > 0, children, spm_unit("spm_unit_size", period))
