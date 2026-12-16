from policyengine_us.model_api import *


class ks_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Kansas Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.sos.ks.gov/publications/KAR/2022/2022_KAR_Volumes_Book_3.pdf#page=29",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm6220.htm",
    )
    defined_for = "ks_tanf_eligible"

    def formula(spm_unit, period, parameters):
        # KEESM 6220 counts support before assignment for eligibility and
        # payment. Assigned support retained by CSS counts only for eligibility.
        maximum_benefit = spm_unit("ks_tanf_maximum_benefit", period)
        countable_income = spm_unit("ks_tanf_countable_income", period)
        # Subtract only assistance-unit members' child support, matching the
        # SSI exclusion applied to countable income (KEESM 4113).
        person = spm_unit.members
        is_member = person("ks_tanf_is_monthly_assistance_unit_member", period)
        assigned_child_support = spm_unit.sum(
            person("ks_tanf_child_support_retained_by_css", period) * is_member
        )
        benefit_countable_income = countable_income - assigned_child_support
        return max_(maximum_benefit - benefit_countable_income, 0)
