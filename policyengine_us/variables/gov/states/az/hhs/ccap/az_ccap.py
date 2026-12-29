from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.az.hhs.ccap.copay.az_ccap_copay import (
    child_copay,
)
from policyengine_us.variables.gov.states.az.hhs.ccap.eligibility.az_ccap_eligible import (
    assisted_children,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def unresolved_family_limit(spm_unit, period, assisted):
    """Could an excluded child have a place on a second application?"""
    person = spm_unit.members
    year = period.this_year
    eligible = assisted_children(spm_unit, period) & ~person(
        "is_in_foster_care", period
    )
    excluded = spm_unit.any(eligible & ~assisted)
    if not np.any(excluded):
        return excluded

    # Missing links and a couple inferred from ages on one return can
    # hide a second family. Capping only the selected invoices then
    # compounds the loss of places. Keep the pooled payment in that case.
    unit = spm_unit.members_entity_id
    first, second = co_resident_parent_indices(person, year)
    first = where(unit[first] == unit, first, -1)
    second = where(unit[second] == unit, second, -1)
    parent = max_(first, second)
    possible_parent = ~person("is_child", year)
    possible_parent[first[first >= 0]] = True
    possible_parent[second[second >= 0]] = True
    missing = spm_unit.any(eligible & (parent < 0))
    common = spm_unit.any(eligible & (first >= 0) & (second >= 0))
    tax = person.tax_unit.reference_entity.members_entity_id
    one_return = spm_unit.min(tax) == spm_unit.max(tax)
    different_parents = spm_unit.max(where(eligible, parent, -1)) != spm_unit.min(
        where(eligible, parent, person.count)
    )
    marital = person.marital_unit
    pair = marital.nb_persons() == 2
    paired = spm_unit.any(possible_parent & pair)
    # The two possible parents must belong to the same confirmed couple.
    confirmed = spm_unit.any(
        pair
        & (marital.sum(possible_parent) == 2)
        & (marital.min(unit) == marital.max(unit))
        & ~marital("is_couple_inferred_from_ages", year)
    )
    inferred = one_return & paired & different_parents & ~common
    parents = spm_unit.sum(possible_parent)
    return (
        excluded & (parents > 1) & (missing | inferred) & ~((parents == 2) & confirmed)
    )


class az_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Arizona Child Care Assistance Program benefit"
    definition_period = MONTH
    defined_for = "az_ccap_eligible"
    documentation = (
        "A dependent's separate charge reduces the household balance even "
        "without attendance. It creates no days. In the 2026 example this "
        "reduces aid by $1,080 to $8,880 under the current bill copay "
        "convention. Applying the copay only to the rate under Appendix B "
        "would give $9,000. Enter a shared marital unit to confirm a couple "
        "when ages alone suggest one. Individual ceilings on complete "
        "invoices then reduce the seven-child example by $2,520 annually."
    )
    reference = (
        "https://des.az.gov/sites/default/files/dl/CCA-1227A.pdf",
        # R6-5-4925 and Appendix B, PDF pages 41 and 44.
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=41",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        assisted_child = person("az_ccap_assisted_child", period)
        reimbursement = person("az_ccap_max_reimbursement", period)
        max_reimbursement = spm_unit.sum(where(assisted_child, reimbursement, 0))
        year = period.this_year
        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        days = person("childcare_attending_days_per_month", year)
        shares = person("shares_childcare_bill", year)
        unpriced = shares & (days > 0)
        invoices = 0
        remainder = bill
        has_invoices = has_input_for_period(
            person.simulation, "pre_subsidy_childcare_expenses", year
        )
        if has_invoices:
            invoices = person("pre_subsidy_childcare_expenses", year)
            # Omitted invoices default to -0.0. An explicit zero means free care.
            omitted = (invoices == 0) & np.signbit(invoices)
            unpriced = unpriced & omitted
            # A filer may repeat the bill. A dependent's separate charge
            # uses part of it even when no attendance days were entered.
            filer = person("is_tax_unit_head_or_spouse", year)
            invoices = where(shares | (days > 0) | ~filer, max_(invoices, 0), 0)
            remainder = max_(bill - spm_unit.sum(invoices), 0)
        covered = assisted_child & (reimbursement > 0)
        authorized = spm_unit.sum(where(covered, invoices, 0))
        authorized = where(bill > 0, min_(authorized, bill), authorized)
        # Attendance identifies children in care, but cannot tell us who paid.
        has_covered = spm_unit.any(unpriced & covered)
        has_uncovered = spm_unit.any(unpriced & ~covered)
        authorized += where(has_covered & ~has_uncovered, remainder, 0)
        copay = spm_unit("az_ccap_copay", period)
        benefit = min_(authorized / MONTHS_IN_YEAR, max_reimbursement) - copay

        # Appendix B limits each provider to its charge and the child's
        # net ceiling. Only apply this additional cap to complete invoices.
        if has_invoices:
            net = max_(reimbursement - child_copay(spm_unit, period, parameters), 0)
            individual = min_(invoices / MONTHS_IN_YEAR, net)
            total = spm_unit.sum(where(covered, individual, 0))
            unresolved = unresolved_family_limit(spm_unit, period, assisted_child)
            benefit = where(
                spm_unit.any(unpriced) | unresolved, benefit, min_(benefit, total)
            )

        # For an ambiguous balance, keep the pre-limit payment up to the
        # assisted children's net ceiling. Both limits apply after copays.
        ambiguous = (remainder > 0) & has_covered & has_uncovered
        if not np.any(ambiguous):
            return max_(benefit, 0)
        eligible = assisted_children(spm_unit, period)
        all_maximum = spm_unit.sum(where(eligible, reimbursement, 0))
        chargeable = eligible & ~person("is_in_foster_care", period)
        daily = parameters(period).gov.states.az.hhs.ccap.copay.daily
        fee = daily[spm_unit("az_ccap_fee_level", period)]
        all_copay = where(
            spm_unit("az_ccap_copay_exempt", period),
            0,
            fee * spm_unit.sum(where(chargeable, days, 0)),
        )
        previous = min_(bill / MONTHS_IN_YEAR, all_maximum) - all_copay
        capped = min_(previous, max_reimbursement - copay)
        return max_(where(ambiguous, capped, benefit), 0)
