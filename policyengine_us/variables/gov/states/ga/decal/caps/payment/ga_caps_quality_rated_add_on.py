from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.decal.caps.payment.ga_caps_quality_rating import (
    GACAPSQualityRating,
)


class ga_caps_quality_rated_add_on(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Georgia CAPS Quality Rated add-on paid to the provider"
    definition_period = MONTH
    defined_for = "ga_caps_eligible"
    reference = (
        "https://www.decal.ga.gov/documents/attachments/CCDFStatePlan25-27.pdf#page=69",
        "https://www.decal.ga.gov/documents/attachments/CommitmenttoQualityPayments.pdf#page=10",
    )

    def formula(spm_unit, period, parameters):
        # DECAL calls this the Commitment to Quality payment. It goes to the
        # provider as a quarterly lump sum, separate from the weekly CAPS
        # payment, so it is not part of the family's benefit (ga_caps) and
        # does not lower the family's child care bill. It is shown here in
        # the month of the CAPS payment it is based on.
        p = parameters(period).gov.states.ga.decal.caps.quality_rated
        person = spm_unit.members

        # The family fee is not split by child, so one rate applies to the whole
        # CAPS payment, weighted by the maximum weekly benefit of each child the
        # payment covers: the children on the family's own case and the children
        # in DFCS custody.
        family_eligible = spm_unit("ga_caps_family_eligible", period)
        family_child = (
            person("ga_caps_eligible_child", period)
            & ~person("is_in_foster_care", period)
            & spm_unit.project(family_eligible)
        )
        covered_child = family_child | person("ga_caps_dfcs_custody_child", period)
        max_weekly = person("ga_caps_maximum_weekly_benefit", period) * covered_child
        sum_max_weekly = spm_unit.sum(max_weekly)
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
        add_on_rate = p.bonus_rate.calc(star_count)
        weighted_add_on = spm_unit.sum(max_weekly * add_on_rate)
        effective_add_on_rate = np.divide(
            weighted_add_on,
            sum_max_weekly,
            out=np.zeros_like(weighted_add_on),
            where=sum_max_weekly > 0,
        )
        caps_payment = spm_unit("ga_caps", period)
        return caps_payment * effective_add_on_rate
