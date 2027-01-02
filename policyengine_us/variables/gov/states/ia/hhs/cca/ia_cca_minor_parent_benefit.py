from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.hhs.cca._minor_parent_application import (
    income_limit_rate,
    is_within_fpg_limit,
    is_young,
    minor_parent_family,
    needs_aid,
    parents_meet_need,
    payable_charges,
    yearly_income,
)
from policyengine_us.variables.gov.states.ia.hhs.cca.copay.ia_cca_exit_fee_level import (
    EXIT_FEE_LEVELS,
)
from policyengine_us.variables.gov.states.ia.hhs.cca.copay.ia_cca_sliding_fee_level import (
    SLIDING_FEE_LEVELS,
)
from policyengine_us.variables.gov.states.ia.hhs.cca.ia_cca_smi import annual_smi_cap


def fee_at_income(income, size, thresholds, fees, levels):
    """Return the fee of the highest level whose threshold income reaches."""
    fee = fees[levels[0]]
    for level in levels[1:]:
        fee = where(income >= thresholds[level][size], fees[level], fee)
    return fee


class ia_cca_minor_parent_benefit(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Iowa CCA benefit on a minor parent's application"
    documentation = """
    From January 2023, the parent on an application is the parent of the child
    in care. For a minor parent, only the income and size of that parent's own
    family count. This is zero unless parent ids show that a minor's child is
    in paid care.
    """
    definition_period = MONTH
    defined_for = "ia_cca_minor_parent_is_known"
    reference = [
        "https://www.legis.iowa.gov/docs/iac/chapter/441.170.pdf#page=4",
        "https://hhs.iowa.gov/media/3816/download#page=60",
    ]

    def formula(spm_unit, period, parameters):
        year = period.this_year
        p = parameters(period).gov.states.ia.hhs.cca
        person = spm_unit.members
        is_parent, in_family = minor_parent_family(person, period, parameters)
        # A parent who needs care too isn't a child on this application.
        in_care = in_family & ~is_parent & needs_aid(person, period)
        is_disabled = person("is_disabled", year)
        special_needs = spm_unit.any(in_care & is_disabled)
        enrolled = spm_unit("ia_cca_enrolled", period)
        size = max_(spm_unit.sum(in_family), 1).astype(int)
        fee_column = min_(size, 13)

        # Iowa Code 237A.13(1)(c) ties the hours to the care provided
        # from 2027. Previously a child at home could lower the threshold.
        activity = p.activity_requirements
        basic_activity = parents_meet_need(
            spm_unit, period, is_parent, activity.weekly_hours
        )
        reduced_hours = special_needs
        if period.start.year < 2027:
            reduced_hours = spm_unit.any(
                in_family & person("ia_cca_eligible_child", period) & is_disabled
            )
        activity_eligible = basic_activity | (
            reduced_hours
            & parents_meet_need(
                spm_unit, period, is_parent, activity.weekly_hours_special_needs
            )
        )

        # 170.2(1)(d)(13) and (35) exclude wages through 14, or 18 for
        # full-time students, until the applying-parent exception takes effect.
        counts_earnings = where(
            p.income.count_minor_parent_earnings,
            is_parent,
            ~is_young(person, period, parameters),
        )
        income = spm_unit.sum(
            yearly_income(person, period, parameters, counts_earnings) * in_family
        )
        within_smi = income <= annual_smi_cap(spm_unit, period, parameters, size)
        income_eligible, basic_care_eligible = [
            is_within_fpg_limit(
                spm_unit,
                period,
                parameters,
                income,
                size,
                income_limit_rate(spm_unit, period, parameters, has_special_needs),
            )
            & (enrolled | within_smi)
            for has_special_needs in (special_needs, False)
        ]
        within_plus = is_within_fpg_limit(
            spm_unit, period, parameters, income, size, p.income.fpl_rate.plus_basic
        )
        in_exit_tier = enrolled & ~(within_plus & within_smi)

        # Between the two income limits, only a child with special needs gets
        # aid. Families eligible without regard to income have no limit.
        income_exception = spm_unit("ia_cca_income_exception", period)
        covers_basic_care = basic_care_eligible | ~special_needs | income_exception
        if period.start.year >= 2027:
            covers_basic_care &= basic_activity | income_exception
        in_care = in_care & (is_disabled | spm_unit.project(covers_basic_care))

        # The fee per unit applies once, to the child with the most units. The
        # exit fee is a share of the cost of each child's care.
        monthly_income = income / MONTHS_IN_YEAR
        sliding = p.copay.sliding_fee
        children = clip(spm_unit.sum(in_care), 1, 3).astype(int)
        unit_fees = {
            level: sliding.unit_fee[level][children] for level in SLIDING_FEE_LEVELS
        }
        unit_fee = fee_at_income(
            monthly_income,
            fee_column,
            sliding.income_thresholds,
            unit_fees,
            SLIDING_FEE_LEVELS,
        )
        units = person("ia_cca_monthly_units", period) * in_care
        charge = person("pre_subsidy_childcare_expenses", period) * in_care
        exit_shares = [
            fee_at_income(
                monthly_income,
                fee_column,
                thresholds,
                p.copay.exit.fee_pct,
                EXIT_FEE_LEVELS,
            )
            for thresholds in (
                p.copay.exit.income_thresholds_special_needs,
                p.copay.exit.income_thresholds_basic,
            )
        ]
        exit_share = where(is_disabled, *[spm_unit.project(s) for s in exit_shares])
        fee = where(
            in_exit_tier,
            spm_unit.sum(charge * exit_share),
            unit_fee * spm_unit.max(units),
        )

        # Families eligible without regard to income pay no fee.
        eligible = spm_unit("ia_cca_asset_eligible", period) & (
            (activity_eligible & income_eligible) | income_exception
        )
        payment = payable_charges(spm_unit, period, in_care)
        return eligible * max_(payment - where(income_exception, 0, fee), 0)
