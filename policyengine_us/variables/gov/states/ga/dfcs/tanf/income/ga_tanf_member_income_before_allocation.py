from policyengine_us.model_api import *


class ga_tanf_member_income_before_allocation(Variable):
    value_type = float
    entity = Person
    label = "Georgia TANF member income after earned income deductions and before allocation"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1615/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1635/",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        member = person("ga_tanf_is_assistance_unit_member", period)
        is_child = person("ga_tanf_is_child", period)
        earned = person("ga_tanf_earned_income_after_disregard", period)
        unearned = person("ga_tanf_gross_unearned_income", period)
        # The care deduction is reported for the unit without a payer.
        # Split it across adult earners in proportion to remaining earnings.
        adult_earnings = earned * member * ~is_child
        total = person.spm_unit.sum(adult_earnings)
        share = np.divide(
            adult_earnings, total, out=np.zeros(person.count), where=total > 0
        )
        care = person.spm_unit("ga_tanf_childcare_deduction", period)
        return member * (max_(earned - care * share, 0) + unearned)
