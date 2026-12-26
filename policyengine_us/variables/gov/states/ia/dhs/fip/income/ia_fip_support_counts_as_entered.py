from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip.income._budget import (
    gross_income,
    income_left,
    second_parent_is_presumed,
    support_may_be_for_others,
)


class ia_fip_support_counts_as_entered(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Iowa FIP leaves child support with the person it is entered on"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=22",
        # PDF pages 7, 53
        "https://hhs.iowa.gov/media/3970/download#page=53",
    )
    documentation = (
        "Child support counts only for a child in the eligible group. When it is "
        "entered on a parent or other caretaker, it may be for someone at home "
        "outside the group, such as a child on SSI, a child whom immigration "
        "status keeps out or a grown child. Then the model makes two counts of "
        "income. One takes all of it as support for the children in the group, "
        "without the $50 exemption, because it may be past due. "
        "The other leaves it with the person it is entered on. The first is used "
        "only if it isn't higher in any income test, because the second then gives "
        "too little whoever the support is for. Entering the support on the child "
        "it is for shows whose it is. The same goes for a caretaker outside the group "
        "when parent ids show that only some of the children in the group are the "
        "caretaker's, or that two such caretakers with support each have children of "
        "their own. Those are two families, and the model computes one grant for "
        "the home, so no entry settles that. It also goes for a home with two or more "
        "children in the group and a relative who cares for them, or a second parent, "
        "if a child in the group has no parent ids. That child may be the "
        "caretaker's own, beside another family's child. The ids settle it. They can "
        "name a parent who lives elsewhere. The second count also applies when "
        "someone at home gets or pays support and only the shared tax unit roles "
        "make a second person a parent. A child whose parents both live at home "
        "gets no support, so that person may be a stepparent, a partner or a grown "
        "child. The parent ids settle it."
    )

    def formula_2010_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip
        disregard = p.income.work_incentive_disregard

        def tests(as_entered):
            """Income in the gross test, the applicant net test and the grant."""
            count = [spm_unit, period, p]
            return [
                gross_income(*count, as_entered),
                sum(income_left(*count, p.need_standard, 0, as_entered)),
                sum(income_left(*count, p.payment_standard, disregard, as_entered)),
            ]

        higher = [usual > entered for usual, entered in zip(tests(False), tests(True))]
        may_be_for_others = support_may_be_for_others(spm_unit, period)
        return second_parent_is_presumed(spm_unit, period) | (
            may_be_for_others & np.any(higher, axis=0)
        )
