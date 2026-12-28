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

        # CCDF Plan 4.3.3 bases the add-on on the net payment made to each
        # provider, the base payment less the family fee, so each child's payment
        # takes the rate of that child's own provider.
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
        child_payment = person("ga_caps_child_payment", period)
        return spm_unit.sum(child_payment * add_on_rate)
