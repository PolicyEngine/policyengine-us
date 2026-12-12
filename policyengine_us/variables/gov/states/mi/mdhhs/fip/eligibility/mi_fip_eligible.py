from policyengine_us.model_api import *


class mi_fip_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Michigan Family Independence Program"
    definition_period = MONTH
    reference = (
        "https://www.michigan.gov/mdhhs/-/media/Project/Websites/mdhhs/Inside-MDHHS/Reports-and-Statistics---Human-Services/State-Plans-and-Federal-Regulations/TANF_State_Plan_2023.pdf",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/bp/public/bem/100.pdf",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/210.pdf#page=16",
    )
    defined_for = StateCode.MI

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        immigration_eligible = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )
        income_eligible = spm_unit("mi_fip_income_eligible", period)
        resources_eligible = spm_unit("mi_fip_resources_eligible", period)
        has_certified_members = spm_unit("mi_fip_certified_group_size", period) > 0

        # NOTE: Time limits and work requirements not modeled

        return (
            demographic_eligible
            & immigration_eligible
            & income_eligible
            & resources_eligible
            & has_certified_members
        )

    def formula_2017(spm_unit, period, parameters):
        person = spm_unit.members
        dependent_child = person(
            "mi_fip_meets_dependent_child_age_limit", period.this_year
        )
        immigration_eligible = person("is_citizen_or_legal_immigrant", period.this_year)
        pregnant = person("is_pregnant", period)
        certified = person("mi_fip_is_certified_group_member", period)

        # An otherwise eligible child receiving SSI can qualify their caretaker.
        # Pregnancy can qualify the group only if the pregnant person is certified.
        has_demographic_inputs = spm_unit.any(dependent_child | pregnant)
        has_valid_basis = spm_unit.any(
            (dependent_child & immigration_eligible) | (pregnant & certified)
        )
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period) & (
            ~has_demographic_inputs | has_valid_basis
        )
        return (
            demographic_eligible
            & (spm_unit("mi_fip_certified_group_size", period) > 0)
            & spm_unit("mi_fip_income_eligible", period)
            & spm_unit("mi_fip_resources_eligible", period)
        )
