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
    first_adult = np.zeros(person.count, dtype=int)
    past = np.zeros(person.count, dtype=bool)
    for month in year.get_subperiods(MONTH):
        age = each_age_in_month(person, month)
        entered = reported(person, "monthly_age", month) | reported(
            person, "age_in_month", month
        )
        first_adult = where(
            entered & (age >= 18) & (first_adult == 0), month.start.month, first_adult
        )
        past |= entered & (age >= 19)
        months = where(
            turning & (age < 18), min(month.start.month + 1, MONTHS_IN_YEAR), months
        )
    months = where(
        turning & (months == 0) & ~past,
        where(first_adult > 0, first_adult, MONTHS_IN_YEAR),
        months,
    )
    # 20 CFR 416.120(c)(4): a first-day birthday moves attainment back
    # one month. A known date also resolves a January birthday.
    birth = person("social_security_birth_month", year).copy()
    day = person("social_security_birth_day", year).copy()
    exact = person("ss_calculator_birth_date", year)
    fip = person("ia_fip_birth_date", year)
    supplied = (exact != "") | (fip != np.datetime64(date.min))
    already_adult = np.zeros(person.count, dtype=bool)
    for i in np.flatnonzero(turning & supplied):
        try:
            birthday = date.fromisoformat(str(exact[i] or fip[i]))
        except ValueError:
            continue
        if birthday.year < year.start.year - 18:
            already_adult[i] = True
        elif birthday.year == year.start.year - 18:
            birth[i] = birth[i] or birthday.month
            day[i] = day[i] or birthday.day
    first = day == 1
    months = where(
        turning & (birth > 0) & (birth <= MONTHS_IN_YEAR), birth - first, months
    )
    return where(already_adult, 0, months)


def _capi_parent_pool(person, month, balances, minors, limit):
    total, count, pool = _ssi_parental_resource_pool(person, month, balances)
    year = month.this_year
    id1 = person("parent_1_id", year)
    id2 = person("parent_2_id", year)
    open_slot = (id1 == 0) | (id2 == 0)
    unnamed = (id1 == 0) & (id2 == 0)
    one_named = minors & (count == 1) & ~unnamed
    children = person("own_children_in_household", year)
    if not np.any(one_named | (minors & open_slot)):
        return total, count, pool

    first, second = co_resident_parent_indices(person, year)
    # MPP 49-040.4 includes a co-resident spouse without a fixed home,
    # even when the SSI pool omitted that spouse.
    spouse = _co_resident_spouse_index(person, month)
    partner = spouse[np.maximum(first, second)]
    married = one_named & (partner >= 0)
    total = total + where(married, balances[partner], 0)
    count = count + married
    needs_parent = one_named & open_slot & ~married
    # Without IDs the SSI tax-unit proxy may miss a parent filing
    # separately. Look for unnamed parents in the child's own SPM unit.
    unlinked = minors & unnamed
    absent = minors & open_slot & ~unnamed & (first < 0) & (second < 0)

    # A linked child, even a grown one, already accounts for one entry.
    remaining = children - linked_child_count(person, year)
    entered = reported(person, "own_children_in_household", year)
    matches = np.zeros(person.count, dtype=int)
    extra = np.zeros(person.count)
    matched_parent = np.full(person.count, -1, dtype=int)
    largest = np.zeros(person.count)
    rows = np.arange(person.count)
    possible_matches = np.zeros(person.count, dtype=int)
    possible_extra = np.zeros(person.count)
    units = person.spm_unit.reference_entity.members_entity_id
    age = person("age", year)
    oldest = np.full(person.count, -np.inf)
    youngest = np.full(person.count, np.inf)
    best_over = np.full(person.count, -np.inf)
    best_total = np.zeros(person.count)
    best_count = np.zeros(person.count, dtype=int)
    best_parent = np.full(person.count, -1, dtype=int)
    largest_parent = np.full(person.count, -1, dtype=int)
    candidates = []
    for row in household_member_indices(person):
        adult = (row >= 0) & ~minors[row]
        named = (first == row) | (second == row)
        # A minor can report a child of their own. Exclude the reporting
        # parent from the children their count must cover.
        available = minors & open_slot & ~named & (row != rows) & (units[row] == units)
        # A count covering every remaining child outweighs the age proxy.
        covers_all = (remaining[row] > 0) & (
            remaining[row] == person.household.sum(available)
        )
        match = (needs_parent | unlinked | absent) & (row >= 0) & available & covers_all
        matches += match
        oldest = where(match, max_(oldest, age[row]), oldest)
        youngest = where(match, min_(youngest, age[row]), youngest)
        matched_parent = where(match, row, matched_parent)
        extra += where(match, balances[row], 0)

        # A missing count leaves an adult in consideration, even with
        # a small age gap. A zero or an exhausted count rules them out.
        possible = (
            (needs_parent | unlinked | absent)
            & adult
            & available
            & ((remaining[row] > 0) | ~entered[row])
        )
        possible |= match
        candidates.append((row, match, possible))
        possible_matches += possible
        mate = spouse[row]
        held = balances[row] + where(mate >= 0, balances[np.maximum(mate, 0)], 0)
        over = round_to_cents(held) - where(mate >= 0, limit.couple, limit.single)
        worse = absent & possible & (over > best_over)
        best_total = where(worse, held, best_total)
        best_count = where(worse, 1 + (mate >= 0), best_count)
        best_over = where(worse, over, best_over)
        best_parent = where(worse, row, best_parent)
        possible_extra += where(possible, balances[row], 0)
        largest_parent = where(
            possible & (mate < 0) & (balances[row] > largest), row, largest_parent
        )
        largest = max_(largest, where(possible & (spouse[row] < 0), balances[row], 0))

    # An older adult's count may refer to the younger parent.
    pair = unlinked & (matches == 2) & (oldest - youngest < PARENT_AGE_GAP)
    total = where(unlinked, where(pair, extra, possible_extra), total)
    count = where(unlinked, where(pair, 2, possible_matches), count)

    # With multiple adults, do not give one possible parent the
    # couple allowance solely because another adult lives in the home.
    sole = where(matches == 1, extra, largest)
    single = (
        unlinked
        & ~pair
        & (possible_matches >= 2)
        & (
            round_to_cents(sole) - limit.single
            > round_to_cents(possible_extra) - limit.couple
        )
    )
    total = where(single, sole, total)
    count = where(single, 1, count)

    # An absent parent leaves one slot. MPP 49-040.4 still includes a
    # resident parent's spouse even when the spouse reports zero children.
    partner = spouse[matched_parent]
    resolved = (matches == 1) & (absent | (unlinked & (partner >= 0)))
    total = where(resolved, extra + where(partner >= 0, balances[partner], 0), total)
    count = where(resolved, 1 + (partner >= 0), count)

    presumed = absent & (matches != 1) & (best_count > 0)
    total = where(presumed, best_total, total)
    count = where(presumed, best_count, count)

    older_generation = (
        needs_parent
        & (matches == 1)
        & (age[matched_parent] - age[np.maximum(first, second)] >= PARENT_AGE_GAP)
    )
    definite = needs_parent & (matches == 1) & ~older_generation
    unresolved = needs_parent & ~definite & (possible_matches > 0)
    # An unconfirmed adult cannot rescue an over-limit named parent.
    # Use the larger excess of the single and combined tests.
    combined = unresolved & (
        round_to_cents(total + possible_extra) - limit.couple
        > round_to_cents(total) - limit.single
    )
    total += where(definite, extra, where(combined, possible_extra, 0))
    # Keep the actual parent rows for siblings. Equal balances alone cannot
    # identify a shared pool, and siblings can file on different returns.
    if not np.any(person.household.sum(minors) > 1):
        # SSI can give unrelated children with no named parent the same empty pool.
        pool = rows
    else:
        chosen = where(matches == 1, matched_parent, largest_parent)
        chosen = where(presumed, best_parent, chosen)
        columns = []
        for row, match, possible in candidates:
            named = (first == row) | (second == row)
            mate = spouse[row]
            named |= (mate >= 0) & ((first == mate) | (second == mate))
            selected = named | ((pair | definite) & match)
            selected |= (combined | (unlinked & ~pair & ~single)) & possible
            selected |= single & (row == chosen)
            family = (row == chosen) | ((mate >= 0) & (mate == chosen))
            selected = where(resolved | presumed, family, selected)
            columns.append(where(selected, row, -1))
        _, pool = np.unique(np.column_stack(columns), axis=0, return_inverse=True)
    return total, count + (definite | combined), pool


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
    excess = np.zeros(person.count)
    divisor = np.ones(person.count, dtype=int)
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
        balances = where(
            recipient, 0, person("ssi_resources_for_deeming", month)
        ).astype(np.float64)
        parents, count, pool = _capi_parent_pool(
            person, month, balances, months > 0, limit
        )
        allowance = where(count > 1, limit.couple, limit.single)
        excess = where(child, max_(0, round_to_cents(parents) - allowance), 0)
        # POMS SI 01330.200 B: divide among applicant children of the same
        # parents. Each failed round removes at least one child from the pool.
        active = child & capi
        while np.any(active):
            siblings = np.bincount(pool[active], minlength=person.count)[pool]
            divisor = where(active, siblings, divisor)
            remaining = active & meets_limit_with_share(
                assets, excess, divisor, ceiling
            )
            if np.array_equal(active, remaining):
                break
            active = remaining

    # A reported unit total retains the unit test. Otherwise add the
    # vehicle to each applicant's assets when the unit test fails.
    unit = person.spm_unit.reference_entity
    supplied = unit.project(reported(unit, "ca_capi_resources", period))
    married = person.spm_unit("spm_unit_is_married", period)
    total = round_to_cents(person.spm_unit("ca_capi_resources", period))
    unit_passes = total <= where(married, limit.couple, limit.single)
    vehicle = person.spm_unit("ca_capi_countable_vehicle_value", period)
    personal_passes = meets_limit_with_share(assets, excess, divisor, ceiling)
    with_vehicle = meets_limit_with_share(assets + vehicle, excess, divisor, ceiling)
    return personal_passes & (unit_passes | (~supplied & with_vehicle))
