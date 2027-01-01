from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


class tx_tanf_four_month_deduction_applies(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Texas TANF grant counts four months of the 90% deduction from January"
    definition_period = MONTH
    defined_for = StateCode.TX
    documentation = (
        "True in a month with wages above the work expense if nobody in the "
        "unit has a positive last reported count from October 2015 through "
        "the previous December or a positive count this year or next January, "
        "TANF receipt is the same in all twelve months, "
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
        # A-1425.3: four uses can bar the deduction until twelve months
        # after denial. Only the worker's own zero starts a new period.
        name = "tx_tanf_disregard_months_used"
        counted = np.zeros(person.count, dtype=bool)
        # Another family's entry stops a worker's old count from carrying forward.
        for back in range((months[0].start.year - 2015) * MONTHS_IN_YEAR - 9, 0, -1):
            prior = months[0].offset(-back)
            entered = reported(person, name, prior)
            if entered.any():
                counted = where(entered, person(name, prior) > 0, counted)
        # December's use shows in next January's count.
        counted = counted | (person(name, months[-1].offset(1)) > 0)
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
