from policyengine_us.model_api import *


class az_tanf_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Arizona TANF assistance unit size"
    definition_period = YEAR
    # A.R.S. §§ 46-101(4) and 46-292(Q)
    reference = (
        "https://www.azleg.gov/ars/46/00292.htm",
        "https://www.azleg.gov/ars/46/00101.htm",
    )
    defined_for = StateCode.AZ

    def formula(spm_unit, period, parameters):
        marked = spm_unit.members("az_tanf_child_only_applicant", period)
        qualified = spm_unit.members("is_citizen_or_legal_immigrant", period)
        return where(
            spm_unit.any(marked),
            spm_unit.sum(marked & qualified),
            spm_unit("spm_unit_size", period),
        )
