from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.nh.dhhs.ccap.payment.nh_ccap_payment_rate import (
    _supplied,
)


def _has_excluded_income(spm_unit, period, parameters):
    """Whether countable income includes amounts that the rule may leave out.

    He-C 6910.06(c)(1) and (7) leave out a grandparent's income and a dependent
    student's earnings. nh_ccap_countable_income still includes both.
    """
    p = parameters(period).gov.states.nh.dhhs.ccap.income.countable_income
    year = period.this_year
    person = spm_unit.members
    earnings = person("employment_income", year) + add(
        person, year, p.self_employment_sources
    )
    is_working_student = (
        person("is_tax_unit_dependent", year)
        & person("is_in_k12_school", year)
        & (earnings != 0)
    )
    age = person("age", year)
    is_head_or_spouse = person("is_tax_unit_head_or_spouse", year)
    youngest_parent = spm_unit.min(where(is_head_or_spouse, age, np.inf))
    is_older_member = ~is_head_or_spouse & (age >= spm_unit.project(youngest_parent))
    has_income = add(person, year, p.sources) != 0
    return spm_unit.any(is_working_student | (is_older_member & has_income))


class nh_ccap_cost_share(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "New Hampshire Child Care Scholarship Program weekly family cost share"
    definition_period = MONTH
    defined_for = StateCode.NH
    reference = (
        "https://gc.nh.gov/rules/state_agencies/he-c6900.html",
        "https://www.dhhs.nh.gov/sr_htm/html/sr_24-08_dated_01_24.htm",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ccap
        year = period.this_year
        countable_income = spm_unit("nh_ccap_countable_income", period)

        # He-C 6910.18(a): the steps start above 100% and 138% of the
        # guideline, so add up the yearly amounts in cents.
        if _supplied(spm_unit, "nh_ccap_countable_income", period):
            cents = np.rint(countable_income.astype(np.float64) * MONTHS_IN_YEAR * 100)
            has_excluded_income = False
        else:
            cents = sum(
                spm_unit.sum(
                    np.rint(spm_unit.members(source, year).astype(np.float64) * 100)
                )
                for source in p.income.countable_income.sources
            )
            has_excluded_income = _has_excluded_income(spm_unit, period, parameters)

        # He-C 6910.18(e): a year's guidelines take effect in July. A family
        # whose income is overstated keeps the current year's, higher guideline.
        guideline = spm_unit("spm_unit_fpg", year)
        if period.start.month < p.cost_share.fpg_update_month:
            earlier_guideline = fpg(
                spm_unit("spm_unit_size", year),
                spm_unit.household("state_group_str", year),
                year,
                parameters,
                year_lag=1,
            )
            guideline = where(has_excluded_income, guideline, earlier_guideline)
        guideline_cents = np.rint(guideline.astype(np.float64) * 100)
        fpg_ratio = where(guideline_cents > 0, cents / guideline_cents, 0)
        # It also moves up a step only from 0.01% above a limit.
        fpg_ratio = where(
            has_excluded_income, np.floor(fpg_ratio * 10_000) / 10_000, fpg_ratio
        )

        # "Greater than" each limit, so a ratio at the limit stays below it.
        flat_amount = p.cost_share.weekly_flat_amount.calc(fpg_ratio, right=True)
        income_share = p.cost_share.income_share_rate.calc(fpg_ratio, right=True)
        return flat_amount + (
            countable_income * income_share / p.cost_share.weeks_per_month
        )
