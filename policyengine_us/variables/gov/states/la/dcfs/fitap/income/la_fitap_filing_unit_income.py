from policyengine_us.model_api import *


class la_fitap_filing_unit_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Louisiana FITAP countable income of the filing unit"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.LA
    reference = (
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-67-SS-III-1203",
        "https://public.powerdms.com/LADCFS/documents/398424",
    )

    def formula(spm_unit, period, parameters):
        # Nobody is left out before 2018.
        return spm_unit("la_fitap_countable_income", period)

    def formula_2018_01_01(spm_unit, period, parameters):
        countable = spm_unit("la_fitap_countable_income", period)
        person = spm_unit.members
        earned = person("la_fitap_earned_income_after_disregard", period)
        unearned = person("tanf_gross_unearned_income", period)
        # B-620-8 counts a child's support whoever reports it.
        support = add(person, period, ["child_support_received"])
        own = earned + unearned - min_(support, max_(unearned, 0))
        outside = person("la_fitap_outside_filing_unit", period)
        theirs = spm_unit.sum(where(outside, own, 0))
        # Back to cents, so that the subtraction leaves no float digits
        # that would cost a dollar when the deficit is rounded down.
        rest = np.round(countable.astype(np.float64) - theirs, 2)
        return where(theirs != 0, max_(rest, 0), countable)
