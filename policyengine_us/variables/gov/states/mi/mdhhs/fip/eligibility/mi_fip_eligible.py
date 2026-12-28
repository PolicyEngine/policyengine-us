from policyengine_us.model_api import *


class mi_fip_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Michigan Family Independence Program"
    definition_period = MONTH
    reference = (
        "https://www.michigan.gov/mdhhs/-/media/Project/Websites/mdhhs/Inside-MDHHS/Reports-and-Statistics---Human-Services/State-Plans-and-Federal-Regulations/TANF_State_Plan_2023.pdf",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/bp/public/bem/100.pdf",
        # PDF pages 2, 8, 16
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/210.pdf#page=2",
    )
    defined_for = StateCode.MI

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        immigration_eligible = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )
        income_eligible = spm_unit("mi_fip_income_eligible", period)
        resources_eligible = spm_unit("mi_fip_resources_eligible", period)

        # NOTE: Time limits and work requirements not modeled

        return (
            demographic_eligible
            & immigration_eligible
            & income_eligible
            & resources_eligible
        )

    def formula_2017(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        # A dependent child qualifies the group even when the child receives
        # SSI. Pregnancy qualifies it only if the pregnant person is certified.
        qualifying = (
            person("mi_fip_meets_dependent_child_age_limit", year)
            & person("is_citizen_or_legal_immigrant", year)
        ) | (
            person("is_pregnant", period)
            & person("mi_fip_is_certified_group_member", period)
        )
        # Drop units that meet the federal test only through people who don't
        # meet Michigan's.
        meets_federal = person("is_person_demographic_tanf_eligible", period)
        only_federal = spm_unit.any(meets_federal) & ~spm_unit.any(qualifying)

        # NOTE: Time limits and work requirements not modeled

        return (
            spm_unit("is_demographic_tanf_eligible", period)
            & ~only_federal
            & (spm_unit("mi_fip_certified_group_size", period) > 0)
            & spm_unit("mi_fip_income_eligible", period)
            & spm_unit("mi_fip_resources_eligible", period)
        )
