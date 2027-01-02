"""Annual cents for Nebraska budget comparisons, before monthly display."""

from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed.ssi_resources_deemed_from_ineligible_parent import (
    _ssi_parental_resource_pool,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)


def cents(value):
    return np.rint(value.astype(float) * 100)


def source_cents(person, year, sources):
    # Preserve supplied aggregates. Otherwise round the underlying sources
    # separately before a float32 aggregate can lose their cents.
    components = {
        "social_security": [
            "social_security_" + name
            for name in ("dependents", "disability", "retirement", "survivors")
        ],
        "pension_income": ["tax_exempt_pension_income", "taxable_pension_income"],
        "total_self_employment_income": [
            "self_employment_income",
            "sstb_self_employment_income",
        ],
    }
    total = np.zeros(person.count)
    for name in sources:
        if name in components and not has_input_for_period(
            person.simulation, name, year
        ):
            for part in components[name]:
                total += cents(person(part, year))
        else:
            total += cents(person(name, year))
    return total


def annual_unearned(person, period, parameters):
    sources = parameters(period.this_year).gov.ssa.ssi.income.sources.unearned
    year = period.this_year
    if has_input_for_period(person.simulation, "ssi_unearned_income", year):
        sources = ["ssi_unearned_income"]
    annual = source_cents(person, year, sources)
    reported = person("ne_aabd_monthly_unearned_income", period)
    return where(reported >= 0, cents(reported) * MONTHS_IN_YEAR, annual) / 100


def liquid_cents(person, year, parameters):
    sources = parameters(year).gov.ssa.ssi.eligibility.resources.countable
    if has_input_for_period(person.simulation, "ssi_countable_resources", year):
        sources = ["ssi_countable_resources"]
    return source_cents(person, year, sources)


def second_parent_by_count(person, period, minor, first, second, named, count):
    year = period.this_year
    # A child with two distinct IDs can only be counted by those parents,
    # even when one or both live elsewhere.
    id_1 = person("parent_1_id", year)
    id_2 = person("parent_2_id", year)
    closed = (id_1 != 0) & (id_2 != 0) & (id_1 != id_2)
    possible = person.household.sum(minor & ~closed).astype(int)
    # The reported count includes adult children. Remove each linked
    # adult once per parent before comparing with the possible minors.
    remaining = count.copy()
    for parent in (first, second):
        np.add.at(possible, parent[minor & closed & (parent >= 0)], 1)
        np.subtract.at(remaining, parent[~minor & (parent >= 0)], 1)

    # A grown child may also explain the count. Use the shared age-gap
    # assumption only for missing links, never to override an entered ID.
    age = person("age", year)
    rows = np.arange(person.count)
    for member in household_member_indices(person):
        possible += (
            (member >= 0)
            & ~minor[member]
            & ~closed[member]
            & (first[member] != rows)
            & (second[member] != rows)
            & (age >= age[member] + PARENT_AGE_GAP)
        )

    unanswered = ~reported(person, "own_children_in_household", year) & (
        ~reported(person, "is_parent", year) | person("is_parent", year)
    )
    spare = remaining > linked_child_count(person, year, minor)
    candidate = ~minor & named & spare & (remaining == possible)
    known = np.maximum(first, second)
    open_slot = minor & ~closed & (known >= 0)
    matches = np.zeros(person.count, dtype=int)
    inferred = np.full(person.count, -1)
    uncertain = ~minor & spare & (remaining < possible)
    silent = ~minor & unanswered
    missing = np.zeros(person.count, dtype=bool)
    spouse = _ssi_spouse_index(person, period)
    unlinked = ~minor & ~named & spare
    ambiguous = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        other = open_slot & (member >= 0) & (member != known)
        match = other & candidate[member]
        matches += match
        inferred[match] = member[match]
        plausible = other & (age[member] >= age + PARENT_AGE_GAP)
        missing |= plausible & silent[member]
        ambiguous |= plausible & uncertain[member]
        # SSI already includes a co-resident spouse in the parent's pool.
        ambiguous |= other & unlinked[member] & (spouse[member] != known)
    ambiguous |= (matches > 1) | ((matches == 0) & missing)
    return where((matches == 1) & ~ambiguous, inferred, -1), ambiguous


def parental_cents(person, period, parameters):
    federal = person("ssi_resources_deemed_from_ineligible_parent", period)
    first, second = co_resident_parent_indices(person, period.this_year)
    linked = (first >= 0) | (second >= 0)
    if not np.any(linked):
        return cents(federal)

    # 469 NAC 2-009.09(E). Only a shared co-resident parent establishes
    # sibling status. Count a full sibling once even if both parents match.
    minor = each_age_in_month(person, period) < 18
    # A count without a link may identify another parent. A named
    # parent's spouse is already included in that child's SSI pool.
    named = np.zeros(person.count, dtype=bool)
    for parent in (first, second):
        named[parent[minor & (parent >= 0)]] = True
    count = person("own_children_in_household", period.this_year)
    inferred, ambiguous = second_parent_by_count(
        person, period, minor, first, second, named, count
    )
    if not np.any((linked & (federal > 0)) | (inferred >= 0)):
        return cents(federal)
    known = np.maximum(first, second)
    first = where(inferred >= 0, known, first)
    second = where(inferred >= 0, inferred, second)
    rows = np.arange(person.count)
    siblings = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        shared = (
            (first >= 0) & ((first == first[member]) | (first == second[member]))
        ) | ((second >= 0) & ((second == first[member]) | (second == second[member])))
        siblings += (member >= 0) & (member != rows) & minor[member] & shared

    savings = person("ssi_resources_for_deeming", period)
    total, parents, pool = _ssi_parental_resource_pool(person, period, savings)
    # Nebraska does not specify how to split savings among several
    # blind or disabled minors. Keep SSI's allocation for the entire pool.
    children = minor & person("is_ssi_aged_blind_disabled", period.this_year)
    multiple = np.bincount(pool[children], minlength=person.count)[pool] > 1
    p = parameters(period).gov.states.ne.dhhs.aabd.parental_allowance
    # SSI already includes a resident spouse. For a newly identified pair
    # the first parent's savings alone may generate no federal excess.
    add_parent = (inferred >= 0) & (parents == 1)
    size = parents + add_parent + siblings
    allowance = (
        where(size > 1, p.pair, p.single) + max_(0, size - 2) * p.additional_sibling
    )
    total_cents = cents(total)
    excess = max_(0, total_cents - allowance * 100)
    # Preserve the allocation among children sharing the same parental
    # resources. Change the allowance before applying each child's share.
    limit = parameters(period).gov.ssa.ssi.eligibility.resources.limit
    federal_allowance = where(parents > 1, limit.couple, limit.individual)
    federal_excess = total_cents - federal_allowance * 100
    # SSI divides equally. Recover the integer divisor before rounding
    # the state share, so half a cent is not perturbed by a float ratio.
    divisor = np.rint(federal_excess / where(federal > 0, federal * 100, 1))
    allocated = np.rint(excess / max_(1, divisor))
    apply_allowance = linked & ~ambiguous & ~multiple & (federal > 0) & (divisor >= 1)
    result = where(apply_allowance, allocated, cents(federal))
    if np.any(add_parent):
        pair_cents = cents(savings[known]) + cents(savings[inferred])
        use_pair = (
            add_parent
            & ~multiple
            & person("is_ssi_resource_deeming_child", period)
            & (
                cents(person("ssi_countable_resources", period))
                <= limit.individual * 100
            )
        )
        result = where(use_pair, max_(0, pair_cents - allowance * 100), result)
    return result


def resources(person, period, parameters):
    year = period.this_year
    assets = liquid_cents(person, year, parameters)
    # Allocate joint mortgage debt in proportion to reported ownership.
    value = cents(person("second_residence_value", year))
    if np.any(value > 0):
        debt = cents(person.tax_unit("second_home_mortgage_balance", year))
        # The tax-unit projector already returns one total per person.
        total = person.tax_unit.sum(value)
        assets += max_(0, value - np.rint(debt * value / max_(1, total)))
    assets += parental_cents(person, period, parameters)
    verified = person("ne_aabd_monthly_resources", period)
    return where(verified >= 0, cents(verified), assets) / 100
