from policyengine_us.model_api import *


class nc_tanf_household_size(Variable):
    value_type = int
    entity = SPMUnit
    documentation = "Payment size for the month. For a year, reports December."
    label = "North Carolina Work First payment household size"
    reference = (
        # PDF pages 13-14, 19
        "https://www.ncdhhs.gov/efs-wf-06-2025a2/open#page=13",
        "https://policies.ncdhhs.gov/wp-content/uploads/wf-114_1-2-2024.pdf#page=2",
        "https://www.govinfo.gov/content/pkg/PLAW-104publ193/pdf/PLAW-104publ193.pdf#page=160",
    )
    definition_period = MONTH
    quantity_type = STOCK
    set_input = set_input_dispatch_by_period
    defined_for = StateCode.NC

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        receives_ssi = person("nc_tanf_receives_ssi", period)
        immigration_eligible = person("nc_tanf_immigration_eligible", period.this_year)
        excluded_student = person("nc_tanf_is_excluded_student", period)
        return spm_unit.sum(~receives_ssi & immigration_eligible & ~excluded_student)
