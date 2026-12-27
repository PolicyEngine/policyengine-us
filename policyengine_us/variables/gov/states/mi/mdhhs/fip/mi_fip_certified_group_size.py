from policyengine_us.model_api import *


class mi_fip_certified_group_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Michigan FIP certified group size"
    definition_period = MONTH
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/210.pdf#page=8",
        "https://www.michigan.gov/-/media/Project/Websites/mdhhs/Folder1/Folder33/TANF_State_Plan_2017.pdf#page=11",
    )
    defined_for = StateCode.MI

    def formula(spm_unit, period, parameters):
        return spm_unit("spm_unit_size", period)

    def formula_2017(spm_unit, period, parameters):
        return add(spm_unit, period, ["mi_fip_is_certified_group_member"])
