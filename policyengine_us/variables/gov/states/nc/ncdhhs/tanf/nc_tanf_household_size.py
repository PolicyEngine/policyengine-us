from policyengine_us.model_api import *


class nc_tanf_household_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "North Carolina Work First payment household size"
    reference = (
        # PDF pages 13-14, 19
        "https://www.ncdhhs.gov/efs-wf-06-2025a2/open#page=13",
        "https://policies.ncdhhs.gov/wp-content/uploads/wf-114_1-2-2024.pdf#page=2",
        "https://www.govinfo.gov/content/pkg/PLAW-104publ193/pdf/PLAW-104publ193.pdf#page=157",
    )
    definition_period = YEAR
    defined_for = StateCode.NC

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        ssi_income = person("ssi", period)
        reported_ssi = person("receives_ssi", period)
        return spm_unit.sum((ssi_income <= 0) & ~reported_ssi)

    def formula_1996_08_22(spm_unit, period, parameters):
        person = spm_unit.members
        ssi_income = person("ssi", period)
        reported_ssi = person("receives_ssi", period)
        immigration_eligible = person("is_citizen_or_legal_immigrant", period)
        eligible_members = (ssi_income <= 0) & ~reported_ssi & immigration_eligible

        return spm_unit.sum(eligible_members)
