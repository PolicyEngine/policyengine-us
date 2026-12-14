from policyengine_us.model_api import *


class ga_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Georgia Temporary Assistance for Needy Families (TANF)"
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28",
        "https://dfcs.georgia.gov/services/temporary-assistance-needy-families/tanf-eligibility-requirements",
        "https://pamms.dhs.ga.gov/dfcs/tanf/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1205/",
        # O.C.G.A. 49-4-181(6) and 49-4-184(a)(1), as amended by 2023 House
        # Bill 129 #page 3,6
        "https://www.legis.ga.gov/api/legislation/document/20232024/217346#page=3",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        # Section 1335: a child who receives SSI still establishes the case
        # for the caretaker, so the test looks at every child in the home
        # who meets the citizenship requirement.
        child_or_pregnant = person("is_person_demographic_tanf_eligible", period)
        meets_citizenship = person("is_citizen_or_legal_immigrant", period.this_year)
        # O.C.G.A. 49-4-184(a)(1): a family with no minor child is eligible
        # only when the applicant is a pregnant woman, so a pregnancy
        # establishes the case through the woman herself. Section 1205 keeps
        # the unborn child of an ineligible head of household in the unit,
        # so an unborn child counted in the unit establishes the case too.
        has_unborn_child = spm_unit("ga_tanf_unborn_children_in_unit", period) > 0
        has_eligible_child = (
            spm_unit.any(child_or_pregnant & meets_citizenship) | has_unborn_child
        )
        has_members = spm_unit("ga_tanf_assistance_unit_size", period) > 0
        deprived = spm_unit("ga_tanf_deprivation_eligible", period)
        income_eligible = spm_unit("ga_tanf_income_eligible", period)
        resources_eligible = spm_unit("ga_tanf_resources_eligible", period)
        return (
            has_eligible_child
            & has_members
            & deprived
            & income_eligible
            & resources_eligible
        )
