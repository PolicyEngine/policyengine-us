from policyengine_us.model_api import *


class nc_tanf_household_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "NC TANF household size excluding SSI recipients and members without qualifying immigration status"
    reference = (
        # PDF pages 13-14, 19
        "https://www.ncdhhs.gov/efs-wf-06-2025a2/open#page=13",
        # PDF pages 12-13, 17
        "https://www.ncdhhs.gov/2022-2025-tanf-state-plan-final-signedpdf/open#page=12",
        "https://policies.ncdhhs.gov/wp-content/uploads/wf111.pdf#page=1",
        "https://policies.ncdhhs.gov/wp-content/uploads/wf-114_1-2-2024.pdf#page=2",
    )
    definition_period = YEAR
    defined_for = StateCode.NC

    def formula(spm_unit, period, parameters):
        return spm_unit.sum(~spm_unit.members("nc_tanf_ssi_recipient", period))

    def formula_2017_02_01(spm_unit, period, parameters):
        # WF-111 requires each member to be a citizen or qualified immigrant.
        person = spm_unit.members
        receives_ssi = person("nc_tanf_ssi_recipient", period)
        qualified = person("nc_tanf_immigration_status_eligible", period)
        return spm_unit.sum(~receives_ssi & qualified)
