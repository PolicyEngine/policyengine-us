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
        "https://pamms.dhs.ga.gov/dfcs/tanf/1335/",
        # O.C.G.A. 49-4-181(6) and 49-4-184(a)(1), as amended by 2023 House
        # Bill 129 #page 3,6
        "https://www.legis.ga.gov/api/legislation/document/20232024/217346#page=3",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        # Section 1335 requires a child living with a caretaker. Use the
        # non-child role as a proxy for the caretaker. Either person may
        # be outside the assistance unit, for example when receiving SSI.
        is_child = person("ga_tanf_is_child", period)
        has_caretaker = spm_unit.any(~is_child)
        # Sections 1305, 1310 and 1315: age, citizenship and deprivation.
        deprived_child = person("ga_tanf_is_deprived_child", period)
        meets_citizenship = person("ga_tanf_immigration_status_eligible_person", period)
        has_eligible_child = spm_unit.any(deprived_child & meets_citizenship)
        # HB 129 allows pregnancy alone to establish a case from July 2023.
        # The unborn child count applies that date and the Section 1205
        # rules for an ineligible pregnant head of household.
        has_unborn_child = spm_unit("ga_tanf_unborn_children_in_unit", period) > 0
        has_family = (has_caretaker & has_eligible_child) | has_unborn_child
        has_members = spm_unit("ga_tanf_assistance_unit_size", period) > 0
        deprived = spm_unit("ga_tanf_deprivation_eligible", period)
        income_eligible = spm_unit("ga_tanf_income_eligible", period)
        resources_eligible = spm_unit("ga_tanf_resources_eligible", period)
        return (
            has_family & has_members & deprived & income_eligible & resources_eligible
        )
