from policyengine_us.model_api import *


class ga_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28",
        "https://pamms.dhs.ga.gov/dfcs/tanf/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1605/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1645/",
    )
    defined_for = "ga_tanf_eligible"

    def formula(spm_unit, period, parameters):
        standard_of_need = spm_unit("ga_tanf_standard_of_need", period)
        # Section 1645: an enrolled family's child support above the Gap is
        # budgeted. An applicant's child support stays out of the grant.
        is_enrolled = spm_unit("is_tanf_enrolled", period)
        child_support = spm_unit("ga_tanf_countable_child_support", period)
        budgeted_child_support = where(is_enrolled, child_support, 0)
        # Section 1605: net countable income is rounded to the nearest
        # dollar, with 50 cents rounded up.
        countable_income = np.floor(
            spm_unit("ga_tanf_countable_income", period) + budgeted_child_support + 0.5
        )
        family_maximum = spm_unit("ga_tanf_family_maximum", period)

        # Benefit = MIN(Standard of Need - Countable Income, Family Maximum)
        benefit_before_max = max_(standard_of_need - countable_income, 0)
        return min_(benefit_before_max, family_maximum)
