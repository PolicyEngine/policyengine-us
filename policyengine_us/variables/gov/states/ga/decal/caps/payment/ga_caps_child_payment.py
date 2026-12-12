from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.ga.decal.caps.payment.ga_caps_provider_type import (
    GACAPSProviderType,
)


class ga_caps_child_payment(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Georgia CAPS payment for the child's care"
    definition_period = MONTH
    defined_for = "ga_caps_eligible_child"
    reference = (
        # PDF pages 27, 54-55, 57, 59
        "https://caps.decal.ga.gov/assets/downloads/CAPS/0-CAPS_Policy-Manual.pdf#page=27",
        "https://caps.decal.ga.gov/assets/downloads/CAPS/07-CAPS_Policy-Priority%20Groups.pdf#page=2",
    )

    def formula(person, period, parameters):
        spm_unit = person.spm_unit
        # Each child's charge. Where the household reports child care expenses
        # child by child, a child's own bill is the charge. Where it reports only
        # the SPM unit's total, the total splits evenly across the children CAPS can
        # cover, so a sibling too old for CAPS takes no share.
        if has_input_for_period(
            person.simulation, "pre_subsidy_childcare_expenses", period.this_year
        ):
            charge = person("pre_subsidy_childcare_expenses", period)
        else:
            expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
            eligible_child_count = spm_unit.sum(
                person("ga_caps_eligible_child", period)
            )
            charge = np.divide(
                expenses,
                eligible_child_count,
                out=np.zeros_like(expenses),
                where=eligible_child_count > 0,
            )

        # CAPS/00-5, 5.4.1 and CAPS/00-7, 7.5: each child in DFCS custody forms a
        # family unit of one and owes no family fee. The family's own case covers
        # its other eligible children.
        dfcs_child = person("ga_caps_dfcs_custody_child", period)
        family_child = (
            person("ga_caps_eligible_child", period)
            & ~person("is_in_foster_care", period)
            & spm_unit("ga_caps_family_eligible", period)
        )
        # Manual 10.5.1 issues each scholarship for an individual child, and 9.6.1
        # pays the lesser of that child's maximum rate and the provider's published
        # rate, so the maximum applies child by child, against each child's charge.
        # 10.7.4.2 and 10.7.4.3: for a child in DFCS custody or a child with a
        # disability CAPS reimburses up to the provider's published rate, so the
        # state maximum doesn't limit that child and the whole charge is paid.
        # 10.7.4.1 keeps informal providers at the maximum unless DECAL approves a
        # negotiated rate, which isn't modeled. Where a child has more than one type
        # of care in a service week, the same sections stop the payment at the
        # provider's published full-time rate. Each child has one care type here and
        # no separate full-time price, so that ceiling isn't modeled. is_disabled
        # stands in for the documented disability that affects learning (CAPS/00-7,
        # 7.7).
        weekly_to_monthly = WEEKS_IN_YEAR / MONTHS_IN_YEAR
        max_monthly = (
            person("ga_caps_maximum_weekly_benefit", period) * weekly_to_monthly
        )
        licensed_provider = (
            person("ga_caps_provider_type", period) != GACAPSProviderType.INFORMAL
        )
        with_disability = family_child & person("is_disabled", period.this_year)
        published_rate_child = licensed_provider & (dfcs_child | with_disability)
        scholarship = where(published_rate_child, charge, min_(charge, max_monthly))

        # Manual 9.4.3 distributes the family fee among the family's scholarships
        # and gives no formula. The fee comes off each child's payment in proportion
        # to it here. That leaves the family's total as the scholarships less the
        # fee, and sets what each child's provider is paid.
        family_base = spm_unit.sum(scholarship * family_child)
        family_fee = spm_unit("ga_caps_family_fee", period)
        family_net = max_(family_base - family_fee, 0)
        net_share = np.divide(
            family_net,
            family_base,
            out=np.zeros_like(family_net),
            where=family_base > 0,
        )
        return where(dfcs_child, scholarship, scholarship * net_share * family_child)
