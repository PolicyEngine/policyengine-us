from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_reported_hours_apply import (
    _self_employment,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_service_level import (
    NHCCAPServiceLevel,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_assistance_group_member import (
    assistance_group_size,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_countable_income import (
    annual_countable_income,
    monthly_income_and_override,
)


def _has_excluded_income(spm_unit, period, parameters):
    """Whether countable income includes amounts that the rule may leave out.

    He-C 6910.06(c)(1), (5) and (7) leave out the income of a grandparent, a
    caretaker relative or a guardian, and a dependent student's earnings.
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
    has_income = add(person, year, p.earned_sources + p.sources) != 0
    has_dependent_income = spm_unit.any(
        is_working_student | (is_older_member & has_income)
    )
    return has_dependent_income | ~spm_unit("nh_ccap_filers_are_parents", period)


def _may_have_more_hours(spm_unit, period, parameters):
    """Whether hours that aren't an entry could raise the service level.

    He-C 6910.07(m) counts training and up to an hour a day of commute time.
    Under (i)(2), one parent's disability leaves the other parent's hours. After
    two years of self-employment, hours follow from net income under (o).
    """
    p = parameters(period).gov.states.nh.dhhs.ccap.service_level
    year = period.this_year
    person = spm_unit.members
    hours = spm_unit("nh_ccap_authorized_activity_hours", period)
    level = p.authorized_hours.calc(hours)
    level_with_commute = p.authorized_hours.calc(hours + p.max_commute_hours)
    is_self_employed, _ = _self_employment(person, period, parameters)
    has_other_hours = person("is_tax_unit_head_or_spouse", year) & (
        person("is_full_time_student", year)
        | person("is_disabled", year)
        | is_self_employed
    )
    is_full_time = level == NHCCAPServiceLevel.FULL_TIME.index
    return (
        (level != level_with_commute)
        | (~is_full_time & spm_unit.any(has_other_hours))
        | ~spm_unit("nh_ccap_reported_hours_apply", period)
    )


def nh_ccap_table_date(period, limit_lag_months):
    """He-C 6910.18(e) updates both tables on the latest July 1."""
    return (
        period.start.offset(-limit_lag_months, MONTH)
        .offset("first-of", YEAR)
        .offset(limit_lag_months, MONTH)
    )


def prior_cost_share(spm_unit, period, parameters, income):
    p = parameters("2023-12-31").gov.states.nh.dhhs.ccap.cost_share
    guideline = spm_unit("spm_unit_fpg", period)
    ratio = where(guideline > 0, income / guideline, 0)
    rate = p.income_share_rate.calc(ratio)
    return p.weekly_flat_amount.calc(ratio) + income * rate / p.weeks_per_month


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
        countable_income = spm_unit("nh_ccap_countable_income", period)
        return prior_cost_share(spm_unit, period, parameters, countable_income)

    def formula_2024(spm_unit, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ccap.cost_share
        countable_income, supplied = monthly_income_and_override(
            spm_unit, period, parameters
        )
        size = assistance_group_size(spm_unit, period.this_year)
        state_group = spm_unit.household("state_group_str", period.this_year)
        guideline_date = nh_ccap_table_date(period, p.fpg_lag_months)
        annual_fpg = fpg(size, state_group, guideline_date, parameters)
        keeps_earlier_steps = ~supplied & (
            _has_excluded_income(spm_unit, period, parameters)
            | _may_have_more_hours(spm_unit, period, parameters)
        )
        annual_fpg = where(
            keeps_earlier_steps, spm_unit("spm_unit_fpg", period.this_year), annual_fpg
        )

        annual, precise = annual_countable_income(spm_unit, period, parameters)
        monthly_basis = supplied | ~precise
        monthly = where(monthly_basis, countable_income, annual / MONTHS_IN_YEAR)
        annual_income = where(monthly_basis, monthly * MONTHS_IN_YEAR, annual)
        fpg_ratio = where(annual_fpg > 0, annual_income / max_(annual_fpg, 1), 0)

        # Income at a published threshold stays in the lower step.
        thresholds = set(
            p.weekly_flat_amount.thresholds + p.income_share_rate.thresholds
        )
        for threshold in thresholds:
            limit = np.round(annual_fpg * threshold, 6)
            monthly_limit = (limit / MONTHS_IN_YEAR).astype(countable_income.dtype)
            # Split wages can sum to one float64 step above exact equality.
            below = where(
                monthly_basis,
                countable_income <= monthly_limit,
                annual <= np.nextafter(limit, np.inf),
            )
            fpg_ratio = where(below, min_(fpg_ratio, threshold), fpg_ratio)

        fpg_ratio = where(
            keeps_earlier_steps, np.floor(fpg_ratio * 10_000) / 10_000, fpg_ratio
        )
        income_share_rate = p.income_share_rate.calc(fpg_ratio, right=True)
        flat_amount = p.weekly_flat_amount.calc(fpg_ratio, right=True)
        share = flat_amount + monthly * income_share_rate / p.weeks_per_month
        fallback = ~supplied & spm_unit(
            "nh_ccap_student_earnings_unsettled", period.this_year
        )
        if fallback.any():
            prior = prior_cost_share(spm_unit, period, parameters, countable_income)
            return where(fallback, prior, share)
        return share
