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
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        # Section 1335: a child who receives SSI still establishes the case
        # for the caretaker, so the test looks at every child in the home
        # who meets the citizenship requirement.
        child_or_pregnant = person("is_person_demographic_tanf_eligible", period)
        meets_citizenship = person("is_citizen_or_legal_immigrant", period.this_year)
        # Section 1205: the unborn child of a pregnant head of household is in
        # the unit even when she is not, so her pregnancy establishes the case.
        is_pregnant = person("is_pregnant", period.this_year)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        has_eligible_child = spm_unit.any(
            (child_or_pregnant & meets_citizenship) | (is_pregnant & head_or_spouse)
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
