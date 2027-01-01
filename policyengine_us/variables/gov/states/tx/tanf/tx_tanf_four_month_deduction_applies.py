from policyengine_us.model_api import *


class tx_tanf_four_month_deduction_applies(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Texas TANF grant counts four months of the 90% deduction from January"
    definition_period = MONTH
    defined_for = StateCode.TX
    documentation = (
        "True in a month with wages above the work expense if nobody in the "
        "unit reports used months of the 90% deduction from January of last year "
        "through next January, TANF receipt is the same in all twelve months, "
        "everybody with such wages is in the certified group or an adult outside "
        "it (tx_tanf_outside_adult), and no other filer is unlikely to be a parent "
        "(tx_tanf_has_unsettled_adult)."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-409",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1420-types-deductions",
    )

    def formula_2016_01_01(spm_unit, period, parameters):
        person = spm_unit.members
        p = parameters(period).gov.states.tx.tanf.income.deductions
        works = (
            person("tx_tanf_gross_earned_income", period) > p.work_expense
        ) & ~person("tx_tanf_outside_adult", period)
        certified = person("tx_tanf_eligible_child", period) | person(
            "tx_tanf_eligible_parent", period
        )
        months = period.this_year.get_subperiods(MONTH)
        # A blank count and a zero count look alike, so only a positive one
        # shows used months. December's use shows in next January's count. A
        # count of last year can still matter in January: the fixed period
        # lasts twelve months, and four used months bar the deduction until
        # twelve months after the aid is denied. Read every month, because an
        # entry of somebody else stores zero for all who leave that month out.
        name = "tx_tanf_disregard_months_used"
        counted = person(name, months[-1].offset(1)) > 0
        for back in range(1, MONTHS_IN_YEAR + 1):
            counted = counted | (person(name, months[0].offset(-back)) > 0)
        received = np.zeros(spm_unit.count)
        for month in months:
            counted = counted | (person(name, month) > 0)
            received = received + (
                spm_unit("is_tanf_enrolled", month) | spm_unit("receives_tanf", month)
            )
        same_all_year = (received == 0) | (received == len(months))
        return (
            spm_unit.any(works)
            & ~spm_unit.any(works & ~certified)
            & ~spm_unit.any(counted)
            & ~spm_unit("tx_tanf_has_unsettled_adult", period)
            & same_all_year
        )
