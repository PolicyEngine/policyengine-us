from policyengine_us.model_api import *


class ga_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Georgia TANF due to income"
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1605/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1645/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/appendix-a/",
    )
    defined_for = StateCode.GA

    def formula(spm_unit, period, parameters):
        # Section 1645: an applicant's child support counts in both income
        # tests. The state collects it once the family receives assistance.
        is_enrolled = spm_unit("is_tanf_enrolled", period)
        child_support = add(spm_unit, period, ["child_support_received"]) * ~is_enrolled
        gross_income = (
            add(
                spm_unit,
                period,
                ["ga_tanf_gross_earned_income", "ga_tanf_gross_unearned_income"],
            )
            + child_support
        )
        gross_income_ceiling = spm_unit("ga_tanf_gross_income_ceiling", period)
        # Rule 290-2-28-.02(1)(j) defines the ceiling as the amount a family
        # "may not exceed", and Section 1605 passes income "equal to or less
        # than" it, so income equal to the ceiling passes. Rule 290-2-28-.13(4)
        # and the state plan word the test as income "below" the ceiling.
        passes_gross_test = gross_income <= gross_income_ceiling

        # Section 1605: net countable income is rounded to the nearest
        # dollar, with 50 cents rounded up.
        countable_income = spm_unit("ga_tanf_countable_income", period)
        net_income = np.floor(countable_income + child_support + 0.5)
        standard_of_need = spm_unit("ga_tanf_standard_of_need", period)
        passes_net_test = net_income < standard_of_need

        return passes_gross_test & passes_net_test
