from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_is_stepparent import (
    paid_premiums,
)


class nd_tanf_minor_caretakers_parents_income(Variable):
    """N.D.A.C. 75-02-01.2-31(2) counts the parents' combined surplus.

    Use the employment expense in 400-19-105-25 for each earner, the support
    and health premium deductions as in 400-19-105-40-55, and one standard
    for both parents and their dependents outside the case (400-19-110-05).
    """

    value_type = float
    entity = SPMUnit
    label = "Income from a minor caretaker's parents for North Dakota TANF"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.ND
    reference = (
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=23",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_105_25.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_105_40_55.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_110_05.htm",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        parent = person("nd_tanf_is_minor_caretakers_parent", period)
        if not np.any(parent):
            return spm_unit.filled_array(0)
        p = parameters(period).gov.states.nd.dhs.tanf
        expense = p.income.deductions.standard_employment_expense
        wages = person("tanf_gross_earned_income", period)
        earned = max_(wages - max_(wages * expense.rate, expense.minimum), 0)
        support = person("nd_tanf_child_support_received", period)
        excluded = max_(person("nd_tanf_excluded_child_support", period), 0)
        unearned = person("nd_tanf_gross_unearned_income", period) - support
        unearned += max_(support - excluded, 0)
        paid = add(person, period, ["child_support_expense", "alimony_expense"])
        net = earned + unearned - max_(paid, 0) - paid_premiums(person, period)

        dependent = person("is_tax_unit_dependent", period.this_year)
        outside = (
            person("nd_tanf_is_left_out_child", period)
            | person("nd_tanf_receives_ssi", period)
            | ~person("is_person_demographic_tanf_eligible", period)
        )
        count = spm_unit.sum(dependent & outside & ~parent)
        children = min_(count, p.benefit.max_children).astype(int)
        needs = p.benefit.standard_of_need[np.full_like(children, 2)][children]
        return max_(spm_unit.sum(where(parent, net, 0)) - needs, 0)
