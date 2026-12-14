from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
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
        # PDF pages 27, 55, 57, 59
        "https://caps.decal.ga.gov/assets/downloads/CAPS/0-CAPS_Policy-Manual.pdf#page=27",
        "https://www.decal.ga.gov/documents/attachments/CCDFStatePlan25-27.pdf#page=69",
        "https://caps.decal.ga.gov/assets/downloads/CAPS/07-CAPS_Policy-Priority%20Groups.pdf#page=2",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.decal.caps
        person = spm_unit.members
        weekly_to_monthly = WEEKS_IN_YEAR / MONTHS_IN_YEAR

        # CCDF Plan §4.3.3 phrases the Quality Rated bonus as a per-provider
        # add-on.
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
        max_weekly = person("ga_caps_maximum_weekly_benefit", period)

        # CAPS/00-5, 5.4.1 and CAPS/00-7, 7.5: each child in DFCS custody forms a
        # family unit of one and owes no family fee.
        dfcs_child = person("ga_caps_dfcs_custody_child", period)
        # Each child's charge. Where the household reports child care expenses
        # child by child, a child's own bill is the charge. Where only the SPM
        # unit's total is known, the total splits among the children of CAPS age in
        # proportion to each child's maximum rate. A family whose total is within
        # its children's maximums is then paid in full, as it would be bill by
        # bill. A sibling too old for CAPS takes no share, and a sibling CAPS can't
        # cover for immigration status still takes one. A part-time child with no
        # days reported has a zero rate and takes no share while a sibling has a
        # rate. Where no child has a rate, the total splits evenly.
        if has_input_for_period(
            spm_unit.simulation, "pre_subsidy_childcare_expenses", period.this_year
        ):
            child_expense = person("pre_subsidy_childcare_expenses", period)
        else:
            expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
            has_rate = spm_unit.project(spm_unit.sum(max_weekly)) > 0
            weight = where(
                has_rate, max_weekly, person("ga_caps_age_eligible_child", period)
            )
            total_weight = spm_unit.project(spm_unit.sum(weight))
            share = np.divide(
                weight,
                total_weight,
                out=np.zeros_like(max_weekly),
                where=total_weight > 0,
            )
            child_expense = spm_unit.project(expenses) * share
        # Manual 10.7.4.2 and 10.7.4.3: for a child in DFCS custody or a child with
        # a disability CAPS reimburses up to the provider's published rate, so the
        # state maximum doesn't limit that child. 10.7.4.1 keeps informal providers
        # at the maximum unless DECAL approves a negotiated rate, which isn't
        # modeled. The child's charge stands in for the published rate, and never
        # lowers the child's limit below the state maximum. Where a child has more
        # than one type of care in a service week, the same sections stop the
        # payment at the provider's published full-time rate. Each child has one
        # care type here and no separate full-time price, so that ceiling isn't
        # modeled.
        max_monthly = max_weekly * weekly_to_monthly
        published_rate_limit = max_(child_expense, max_monthly)
        licensed_provider = (
            person("ga_caps_provider_type", period) != GACAPSProviderType.INFORMAL
        )
        dfcs_limit = where(licensed_provider, published_rate_limit, max_monthly)
        dfcs_payment = spm_unit.sum(
            min_(child_expense, dfcs_limit) * (1 + bonus_rate) * dfcs_child
        )

        # The family's own case covers its other eligible children, less the family
        # fee.
        family_eligible = spm_unit("ga_caps_family_eligible", period)
        family_child = (
            person("ga_caps_eligible_child", period)
            & ~person("is_in_foster_care", period)
            & spm_unit.project(family_eligible)
        )
        family_max_weekly = spm_unit.sum(max_weekly * family_child)
        # Manual 10.5.1 issues each scholarship for an individual child, and 9.6.1
        # pays the lesser of that child's maximum rate and the provider's published
        # rate, so the maximum applies child by child, against each child's charge.
        # A child with a disability at a licensed provider is paid the whole charge
        # (10.7.4.3). is_disabled stands in for the documented disability that
        # affects learning (CAPS/00-7, 7.7).
        published_rate_child = (
            family_child & person("is_disabled", period.this_year) & licensed_provider
        )
        child_payment = where(
            published_rate_child, child_expense, min_(child_expense, max_monthly)
        )
        family_base = spm_unit.sum(child_payment * family_child)
        family_fee = spm_unit("ga_caps_family_fee", period)
        family_net = max_(family_base - family_fee, 0)
        # We don't distinguish provider rating per child within the family's case at
        # the moment, so we collapse to one effective bonus rate weighted by each
        # child's maximum weekly benefit.
        weighted_bonus = spm_unit.sum(max_weekly * bonus_rate * family_child)
        effective_bonus_rate = np.divide(
            weighted_bonus,
            family_max_weekly,
            out=np.zeros_like(weighted_bonus),
            where=family_max_weekly > 0,
        )
        return family_net * (1 + effective_bonus_rate) + dfcs_payment
