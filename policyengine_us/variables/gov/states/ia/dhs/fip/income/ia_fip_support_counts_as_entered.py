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
        "Enter in child_support_expense only ordered support actually paid for "
        "children living elsewhere, including arrears. Omit payments for children "
        "now home even when both parents are present. "
        "Child support counts only for a child in the eligible group. When it is "
        "entered on a parent or other caretaker, it may be for someone at home "
        "outside the group, such as a child on SSI, a child whom immigration "
        "status keeps out or a grown child. When that caretaker is outside the "
        "group, such as a parent on SSI, it may also be for a child who lives "
        "elsewhere and gets it. The same goes for every caretaker if the parent ids "
        "let in a half-sibling. Then the model makes two counts of "
        "income. One takes all of it as support for the children in the group, "
        "without the $50 exemption, because it may be past due. "
        "The other leaves it with the person it is entered on, and it leaves out the "
        "children whom only a reported role or parent ids let in, with the parents "
        "they bring. The first is used "
        "only if it isn't higher in any income test, because the second then gives "
        "too little whoever the support is for. Entering the support on the child "
        "it is for shows whose it is. The second count also applies when only the "
        "shared tax unit roles make a second person a parent, and someone at home "
        "gets or pays support or has the reported role of another relative. Support "
        "usually comes from a parent who lives elsewhere, so that person may be a "
        "stepparent, a partner or a grown child. The parent ids settle it."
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
        separate = spm_unit.any(spm_unit.members("ia_fip_separate_applicant", period))
        return ~separate & (
            second_parent_is_presumed(spm_unit, period)
            | (may_be_for_others & np.any(higher, axis=0))
        )
