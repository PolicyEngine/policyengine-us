from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _co_resident_spouse_index,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed.ssi_resources_deemed_from_ineligible_parent import (
    _ssi_parental_resource_pool,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


def capi_deeming_months(person, year):
    """Last month with parental resources, or zero for an adult all year."""
    child = person("is_child", year)
    months = where(child, MONTHS_IN_YEAR, 0)
    turning = np.floor(person("age", year)) == 18
    if not np.any(turning):
        return months
    # 20 CFR 416.1165(g)(7): include the month of attainment. A reported
    # age of 17 establishes minority through at least that month.
    for month in year.get_subperiods(MONTH):
        under = each_age_in_month(person, month) < 18
        months = where(
            turning & under, min(month.start.month + 1, MONTHS_IN_YEAR), months
        )
    # 20 CFR 416.120(c)(4): a first-day birthday moves attainment back
    # one month. A known date also resolves a January birthday.
    birth = person("social_security_birth_month", year)
    first = person("social_security_birth_day", year) == 1
    return where(
        turning & (birth > 0) & (birth <= MONTHS_IN_YEAR), birth - first, months
    )


def _capi_parent_pool(person, month, balances, minors):
    total, count, _ = _ssi_parental_resource_pool(person, month, balances)
    year = month.this_year
    id1 = person("parent_1_id", year)
    id2 = person("parent_2_id", year)
    open_slot = (id1 == 0) | (id2 == 0)
    unnamed = (id1 == 0) & (id2 == 0)
    needs_parent = minors & open_slot & (count == 1) & ~unnamed
    children = person("own_children_in_household", year)
    # On separate returns the tax-unit proxy can see just one of two
    # parents who each report both children.
    both_children = (
        minors
        & unnamed
        & (person.household.sum(minors) == 2)
        & ~person.household.any(minors & ~unnamed)
        & (person.household.sum(~minors) == 2)
    )
    if not np.any(needs_parent | both_children):
        return total, count

    first, second = co_resident_parent_indices(person, year)
    # MPP 49-040.4 includes a co-resident spouse without a fixed home,
    # even when the SSI pool omitted that spouse.
    spouse = _co_resident_spouse_index(person, month)
    partner = spouse[np.maximum(first, second)]
    married = needs_parent & (partner >= 0)
    total = total + where(married, balances[partner], 0)
    count = count + married
    needs_parent &= ~married

    # A linked child, even a grown one, already accounts for one entry.
    remaining = children - linked_child_count(person, year)
    entered = reported(person, "own_children_in_household", year)
    age = person("age", year)
    matches = np.zeros(person.count, dtype=int)
    extra = np.zeros(person.count)
    possible_matches = np.zeros(person.count, dtype=int)
    possible_extra = np.zeros(person.count)
    for row in household_member_indices(person):
        adult = (row >= 0) & ~minors[row]
        named = (first == row) | (second == row)
        available = minors & open_slot & ~named
        # A count covering every remaining child outweighs the age proxy.
        covers_all = (remaining[row] > 0) & (
            remaining[row] == person.household.sum(available)
        )
        match = (needs_parent | both_children) & adult & available & covers_all
        matches += match
        extra += where(match, balances[row], 0)

        # If the second relationship is open, retain the combined test
        # for a lone plausible adult. An explicit zero rules them out.
        possible = (
            needs_parent
            & adult
            & ~named
            & (age[row] >= age + PARENT_AGE_GAP)
            & ((remaining[row] > 0) | ~entered[row])
        )
        possible_matches += possible
        possible_extra += where(possible, balances[row], 0)

    pair = both_children & (matches == 2)
    definite = needs_parent & (matches == 1)
    unresolved = needs_parent & (matches == 0) & (possible_matches == 1)
    total = where(pair, extra, total + where(definite, extra, 0))
    total += where(unresolved, possible_extra, 0)
    return total, where(pair, 2, count + definite + unresolved)


class ca_capi_resource_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Meets the California CAPI individual or couple resource limit"
    definition_period = YEAR
    defined_for = StateCode.CA
    # California Eligibility and Assistance Standards, MPP 49-040.1, .4 and .5.
    reference = "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/16EAS.pdf"

    def formula(person, period, parameters):
        # The annual unit can pay if any month passes. Parental deeming
        # can end during the year, so December is the least restrictive.
        months = capi_deeming_months(person, period)
        return capi_resource_passes(person, period, parameters, months, MONTHS_IN_YEAR)


def capi_resource_passes(person, period, parameters, months, payment_month):
    # MPP 49-040.1 applies the limit to the individual or couple.
    limit = parameters(period).gov.states.ca.cdss.capi.resources.limit
    # MPP 49-040.4 includes a spouse even without a fixed residence.
    spouse = _co_resident_spouse_index(person, period)
    ceiling = where(spouse >= 0, limit.couple, limit.single)
    own = person("ssi_countable_resources", period).astype(np.float64)
    assets = own + where(spouse >= 0, own[np.maximum(spouse, 0)], 0)

    # The SSI child gate excludes CAPI applicants. Reuse its parent
    # links and pension-free balances (49-040.62) with CAPI's limits.
    child = months >= payment_month
    if np.any(child):
        month = period.first_month
        # The final grant depends on this test. Check the parent's own
        # resources and income before adding any parental excess.
        capi = (
            person("ca_capi_eligible_person", period)
            & (round_to_cents(assets) <= ceiling)
            & (
                person("ca_capi_countable_income", month)
                < person("ca_capi_payment_standard", month)
            )
        )
        paid = reported(person, "ca_capi_person", month)
        if np.any(paid):
            capi = where(paid, person("ca_capi_person", month) > 0, capi)
        recipient = (person("ssi", month) > 0) | capi
        balances = where(recipient, 0, person("ssi_resources_for_deeming", month))
        parents, count = _capi_parent_pool(person, month, balances, months > 0)
        allowance = where(count > 1, limit.couple, limit.single)
        excess = max_(0, round_to_cents(parents) - allowance)
        assets = assets + where(child, excess, 0)

    # Neither a vehicle nor a reported unit total identifies an owner.
    # Keep the unit test for those amounts without overriding known assets.
    unit = person.spm_unit.reference_entity
    supplied = unit.project(reported(unit, "ca_capi_resources", period))
    married = person.spm_unit("spm_unit_is_married", period)
    total = round_to_cents(person.spm_unit("ca_capi_resources", period))
    unit_passes = total <= where(married, limit.couple, limit.single)
    vehicle = person.spm_unit("ca_capi_countable_vehicle_value", period)
    personal_passes = round_to_cents(assets) <= ceiling
    with_vehicle = round_to_cents(assets + vehicle) <= ceiling
    return personal_passes & (unit_passes | (~supplied & with_vehicle))
