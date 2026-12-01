from policyengine_us.model_api import *


class nd_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for North Dakota TANF"
    definition_period = MONTH
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_110_15.htm",
        # PDF pages 4, 29–30
        "https://ndlegis.gov/prod/acdata/pdf/75-02-01.2.pdf#page=4",
    )
    defined_for = StateCode.ND

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        person = spm_unit.members
        ssi_child = person("nd_tanf_ssi_child", period)
        age_eligible_or_pregnant = person("is_person_demographic_tanf_eligible", period)
        is_dependent = person("is_tax_unit_dependent", period)
        has_included_child = spm_unit.any(
            age_eligible_or_pregnant & is_dependent & ~ssi_child
        )
        child_count = spm_unit.sum(age_eligible_or_pregnant & is_dependent)
        age = person("age", period.this_year)
        sole_ssi_child_under_18 = (child_count == 1) & spm_unit.any(
            ssi_child & (age < 18)
        )
        has_pregnancy = spm_unit.any(person("is_pregnant", period))
        demographic_eligible = demographic_eligible & (
            ~spm_unit.any(ssi_child)
            | has_included_child
            | sole_ssi_child_under_18
            | has_pregnancy
        )
        immigration_eligible = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )
        income_eligible = spm_unit("nd_tanf_income_eligible", period)
        resources_eligible = spm_unit("nd_tanf_resources_eligible", period)
        return (
            demographic_eligible
            & immigration_eligible
            & income_eligible
            & resources_eligible
        )
