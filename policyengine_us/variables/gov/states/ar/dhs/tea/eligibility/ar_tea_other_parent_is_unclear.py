from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    receives_ssi,
    unclear_support,
    under_age_limit,
)


class ar_tea_other_parent_is_unclear(Variable):
    value_type = bool
    entity = Person
    label = "Unclear child support decides whether a family with this person gets Arkansas TEA"
    documentation = (
        "A parent on SSI receives child support, and one of that parent's children is "
        "outside the assistance unit. The entry doesn't show whose support it is. With "
        "this person as the other parent the family gets a grant without the support "
        "and none with all of it. Then a missing parent id doesn't make this person "
        "the other parent. Enter each child's support on the child."
    )
    definition_period = MONTH
    defined_for = StateCode.AR
    # 20 CAR § 502-504(c)(5), PDF page 105.
    reference = "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=105"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.dhs.tea
        if not p.payment_standard.excludes_ssi_recipients:
            return False
        support = person.spm_unit.max(unclear_support(person, period, p.eligibility))
        if not support.any():
            return False
        work = p.income.work_deduction
        enrolled = person.spm_unit("is_tanf_enrolled", period)
        kept = (1 - work.expense_rate) * where(enrolled, 1 - work.incentive_rate, 1)
        earned = person("tanf_gross_earned_income", period).astype(float) * kept
        unearned = max_(
            person("tanf_gross_unearned_income", period).astype(float),
            0,
        )
        child = under_age_limit(
            person, period, p.eligibility.child_age_limit
        ) & ~receives_ssi(person, period)
        of_children = person.spm_unit.sum(where(child, unearned, 0))
        income = np.round(earned + unearned + of_children, 2)
        limit = p.income.income_limit
        return (income <= limit) & (np.round(income + support, 2) > limit)
