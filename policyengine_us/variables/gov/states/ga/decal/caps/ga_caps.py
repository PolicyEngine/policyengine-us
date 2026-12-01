from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.decal.caps.payment.ga_caps_provider_type import (
    GACAPSProviderType,
)
from policyengine_us.variables.gov.states.ga.decal.caps.payment.ga_caps_quality_rating import (
    GACAPSQualityRating,
)


class ga_caps(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Georgia CAPS benefit amount"
    definition_period = MONTH
    defined_for = "ga_caps_eligible"
    reference = (
        "https://caps.decal.ga.gov/assets/downloads/CAPS/0-CAPS_Policy-Manual.pdf#page=59",
        "https://caps.decal.ga.gov/assets/downloads/CAPS/0-CAPS_Policy-Manual.pdf#page=55",
        "https://www.decal.ga.gov/documents/attachments/CCDFStatePlan25-27.pdf#page=69",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.decal.caps
        person = spm_unit.members

        weekly_to_monthly = WEEKS_IN_YEAR / MONTHS_IN_YEAR
        max_monthly = (
            person("ga_caps_maximum_weekly_benefit", period) * weekly_to_monthly
        )
        expenses = max_(spm_unit("spm_unit_pre_subsidy_childcare_expenses", period), 0)
        family_fee = spm_unit("ga_caps_family_fee", period)
        in_custody = person("is_in_foster_care", period)
        dfcs_rate_in_effect = p.rates.dfcs_published_rate_in_effect & spm_unit.any(
            in_custody
        )

        eligible_child = person("ga_caps_eligible_child", period)
        reported_charges = person("pre_subsidy_childcare_expenses", period)
        # Core can distinguish supplied bills from the general expense formula's
        # equal split, which also includes siblings above the CAPS age limit.
        if (
            person.simulation._get_recorded_input_array(
                "pre_subsidy_childcare_expenses", period.this_year
            )
            is None
        ):
            reported_charges = np.zeros_like(reported_charges)
        has_reported_charges = spm_unit.any(reported_charges != 0)
        estimated_share = expenses / max_(spm_unit.sum(eligible_child), 1)
        child_charges = where(
            spm_unit.project(has_reported_charges),
            max_(reported_charges, 0),
            spm_unit.project(estimated_share),
        )

        provider_type = person("ga_caps_provider_type", period)
        formal_provider = (
            (provider_type == GACAPSProviderType.CENTER)
            | (provider_type == GACAPSProviderType.FAMILY)
            | (provider_type == GACAPSProviderType.LICENSE_EXEMPT)
        )
        authorized_rate = person("ga_caps_dfcs_weekly_rate", period)
        cap = select(
            [in_custody & (authorized_rate >= 0), in_custody & formal_provider],
            [authorized_rate * weekly_to_monthly, child_charges],
            default=max_monthly,
        )
        child_base = where(eligible_child, min_(child_charges, cap), 0)
        fee_applies = ~in_custody & (child_base > 0)
        fee_share = family_fee / max_(spm_unit.sum(fee_applies), 1)
        child_net_base = max_(
            child_base - where(fee_applies, spm_unit.project(fee_share), 0), 0
        )

        quality_rating = person("ga_caps_quality_rating", period)
        star_count = select(
            [
                quality_rating == GACAPSQualityRating.ONE_STAR,
                quality_rating == GACAPSQualityRating.TWO_STAR,
                quality_rating == GACAPSQualityRating.THREE_STAR,
            ],
            [1, 2, 3],
            default=0,
        )
        bonus_rate = p.quality_rated.bonus_rate.calc(star_count)
        child_based_payment = spm_unit.sum(child_net_base * (1 + bonus_rate))

        # Units outside the DFCS rate rule use the pooled schedule calculation.
        sum_max_monthly = spm_unit.sum(max_monthly)
        pooled_net_base = max_(min_(expenses, sum_max_monthly) - family_fee, 0)
        weighted_bonus = spm_unit.sum(max_monthly * bonus_rate)
        effective_bonus_rate = np.divide(
            weighted_bonus,
            sum_max_monthly,
            out=np.zeros_like(weighted_bonus),
            where=sum_max_monthly > 0,
        )
        return where(
            dfcs_rate_in_effect,
            child_based_payment,
            pooled_net_base * (1 + effective_bonus_rate),
        )
