from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nv.dwss.tanf.income.nv_tanf_gross_earned_income import (
    nv_tanf_on_ssi,
)
from policyengine_us.variables.gov.states.nv.dwss.tanf.nv_tanf_standard_unit_size import (
    nv_tanf_rests_on_pregnancy,
)


class nv_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Nevada TANF eligible"
    definition_period = MONTH
    reference = (
        "https://dss.nv.gov/TANF/TANF_FAQ/",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-300--household-determination-nov-2024-ada.pdf#page=5",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-300--household-determination-nov-2024-ada.pdf#page=6",
    )
    defined_for = StateCode.NV

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("nv_tanf_demographic_eligible", period)

        # The size-one table minimum cannot qualify an otherwise ineligible unit.
        person = spm_unit.members
        meets_requirement = person("nv_tanf_meets_immigration_requirement", period)
        qualifies = meets_requirement
        if period.start >= (2015, 5, 1):
            # A-1010.2.1 allows benefits for the remaining eligible members.
            member = person("nv_tanf_is_assistance_unit_member", period)
            outside = person("nv_tanf_exclude_outside_earnings", period)
            on_ssi = nv_tanf_on_ssi(person, period)
            qualifies = qualifies & member & ~outside & ~on_ssi
            # A-323: the only child must meet the citizenship requirement.
            child = person("is_person_demographic_tanf_eligible", period)
            qualifies = qualifies & spm_unit.project(
                spm_unit.any(child & meets_requirement) | ~spm_unit.any(child)
            )
            if period.start >= (2024, 11, 1):
                # A-322: without a child only the pregnant woman is entitled to aid.
                unborn = nv_tanf_rests_on_pregnancy(spm_unit, period, parameters)
                pregnant = person("is_pregnant", period.this_year)
                qualifies = qualifies & (pregnant | ~spm_unit.project(unborn))
        immigration_eligible = spm_unit.any(qualifies)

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
