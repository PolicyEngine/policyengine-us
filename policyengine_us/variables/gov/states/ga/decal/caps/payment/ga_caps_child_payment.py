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
        "https://caps.decal.ga.gov/assets/downloads/CAPS/AppendixD-Family%20Fee%20Assessment%20Chart.pdf",
    )

    def formula(person, period, parameters):
        spm_unit = person.spm_unit
        max_weekly = person("ga_caps_maximum_weekly_benefit", period)
        # Each child's charge. Where a family reports child care expenses
        # child by child, a child's own bill is the charge. Where only the SPM
        # unit's total is known, the total splits among the children of CAPS age in
        # proportion to each child's maximum rate. A family whose total is within
        # its children's maximums is then paid in full, as it would be bill by
        # bill. A sibling too old for CAPS takes no share, and a sibling CAPS can't
        # cover for immigration status still takes one. A part-time child with no
        # days reported has a zero rate and takes no share while a sibling has a
        # rate. Where no child has a rate, the total splits evenly.
        # A child with an entered charge takes no share, including a charge of
        # 0 for free care: an omitted entry reads as -0.0 and an entered zero
        # as 0 (see shares_childcare_bill).
        expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        has_person_input = has_input_for_period(
            person.simulation, "pre_subsidy_childcare_expenses", period.this_year
        )
        own_charge = person("pre_subsidy_childcare_expenses", period)
        reports_charge = has_person_input & ~np.signbit(own_charge)
        shares_bill = person("ga_caps_age_eligible_child", period) & ~reports_charge
        sharer_rate = max_weekly * shares_bill
        has_rate = spm_unit.sum(sharer_rate) > 0
        weight = where(has_rate, sharer_rate, shares_bill)
        total_weight = spm_unit.sum(weight)
        share = np.divide(
            weight,
            total_weight,
            out=np.zeros_like(max_weekly),
            where=total_weight > 0,
        )
        split_charge = expenses * share
        # The choice is made family by family. An input supplied for one family
        # applies to the whole simulation, so every other family reads zero
        # child by child. A family itemizes when one of its members has a
        # charge above zero; any other family's total is split.
        if has_person_input:
            itemizes = spm_unit.any(own_charge > 0)
            charge = where(itemizes, own_charge, split_charge)
        else:
            charge = split_charge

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
        max_monthly = max_weekly * weekly_to_monthly
        licensed_provider = (
            person("ga_caps_provider_type", period) != GACAPSProviderType.INFORMAL
        )
        with_disability = family_child & person("is_disabled", period.this_year)
        published_rate_child = licensed_provider & (dfcs_child | with_disability)
        scholarship = where(published_rate_child, charge, min_(charge, max_monthly))

        # Manual 9.4.3 (p.54) says the family fee "will be distributed among the
        # scholarships", and Appendix D says it "will be divided among all children
        # in care". Neither gives a formula: the manual's revision history (p.55)
        # records "evenly distributed" in July 2018 and "distributed" from October
        # 2024. The fee comes off each child's payment in proportion to it here.
        # That keeps every child's net payment at or above zero and leaves the
        # family's total as the scholarships less the fee. The split sets only what
        # each child's provider is paid, and with it the Quality Rated add-on. An
        # even split would move those shares.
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
