"""Nebraska independent budgets with identified non-spouse essential persons."""

from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_member_indices,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd._budget import (
    annual_unearned,
    cents,
    resources,
)


def _approved_total(person, period, amounts=None):
    """Sum each approved person's amount once, or count approved members."""
    total = np.zeros(person.count)
    if period.start.year < 2021:
        return total
    client = person("ne_aabd_essential_person_client_id", period)
    if not np.any(client > 0):
        return total

    year = period.this_year
    ids = person("person_id", year)
    spouse = _ssi_spouse_index(person, year)
    own = np.arange(person.count)
    target = np.full(person.count, -1, dtype=int)
    matches = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        named = (member >= 0) & (client > 0) & (client == ids[member])
        target = where(named, member, target)
        matches += named
    approved = (matches == 1) & (target != own) & (target != spouse)
    np.add.at(total, target[approved], 1 if amounts is None else amounts[approved])
    joint = person("ne_aabd_couple_rate_applies", period)
    arrangement = person("ne_aabd_living_arrangement", period)
    independent = arrangement == arrangement.possible_values.INDEPENDENT
    combined = where(joint, _ssi_couple_total(person, year, total), total)
    return where(independent, combined, 0)


def extra_resources(person, period, parameters):
    count = _approved_total(person, period)
    if not np.any(count):
        return count, count, 0
    p = parameters(period).gov.states.ne.dhhs.aabd.resource_limit
    assets = _approved_total(
        person, period, cents(resources(person, period, parameters))
    )
    return count, assets / 100, p.additional_essential_person


def extra_income(person, period, parameters):
    if not np.any(person("ne_aabd_essential_person_client_id", period)):
        return np.zeros(person.count)
    available = person("ne_aabd_essential_person_income", period)
    default = cents(annual_unearned(person, period, parameters))
    income = where(available >= 0, cents(available) * MONTHS_IN_YEAR, max_(0, default))
    total = _approved_total(person, period, income) / (100 * MONTHS_IN_YEAR)
    return where(person("ne_aabd_couple_rate_applies", period), total / 2, total)


def _married_cap(person, period):
    # 469 NAC ch. 3, first full month after June 6, 2022. Without
    # schedule 469-000-202 keep the single cap for an earning spouse.
    year = period.this_year
    spouse = _ssi_spouse_index(person, year)
    if period.start.date.isoformat() < "2022-07-01" or not np.any(spouse >= 0):
        return np.zeros(person.count, dtype=bool)
    works = (
        (person("employment_income", year) != 0)
        | (person("total_self_employment_income", year) != 0)
        | (person("farm_income", year) != 0)
        | (person("partnership_s_corp_income", year) != 0)
        | (person("ne_aabd_monthly_earnings", period) > 0)
    )
    return (spouse >= 0) & ~works[np.maximum(spouse, 0)]


def independent_need(person, period, p, *, exclude_essential=False):
    """Compute annual unit need in cents before the equal split for couples."""
    year = period.this_year
    joint = person("ne_aabd_couple_rate_applies", period)
    count = _approved_total(person, period).astype(int)
    size = 1 + joint.astype(int)
    if not exclude_essential:
        size += count
    table = p.standard_of_need.independent
    largest = max(map(int, table))
    basic = table[min_(size, largest)]
    if np.any(size > largest):
        basic = basic + max_(size - largest, 0) * p.standard_of_need.additional_person

    married = _married_cap(person, period)
    cap = where(
        (size > 1) | married, p.shelter_allowance.multiple, p.shelter_allowance.single
    )
    actual = cents(person.spm_unit("housing_cost", year))
    member_rent = count > 0
    receipt = (person("ssi", period) > 0) | person("receives_ssi", period)
    if period.start.year >= 2021:
        spouse = _ssi_spouse_index(person, year)
        unit = person.spm_unit.reference_entity.members_entity_id
        together = (spouse >= 0) & (unit == unit[np.maximum(spouse, 0)])
        shared = person.spm_unit.nb_persons() > 1 + together.astype(int)
        member_rent |= shared & ~receipt
        # 469 NAC 3-006.02B4a(2)(b), then 3-004.02(B)(v)(1)(b).
        # Confirmation establishes sharing without relative responsibility.
        # The verified budget expense below takes precedence over this share.
        prorate = (
            shared
            & (spouse < 0)
            & (count == 0)
            & person("ne_aabd_shared_shelter_confirmed", period)
        )
        actual = where(prorate, actual / person.spm_unit.nb_persons(), actual)
        member_rent &= ~prorate
    if np.any(member_rent):
        # A group-level mortgage does not establish client ownership. Use
        # verified totals for owner expenses or rent paid by budget members.
        rent = cents(person("rent", year))
        paid = where(joint | ~receipt, _ssi_couple_total(person, year, rent), rent)
        if not exclude_essential:
            paid += _approved_total(person, period, rent)
        actual = where(member_rent, paid, actual)
    if not exclude_essential:
        verified = person("ne_aabd_verified_shelter", period)
        actual = where(verified >= 0, cents(verified) * MONTHS_IN_YEAR, actual)
    return basic * 100 * MONTHS_IN_YEAR + min_(actual, cap * 100 * MONTHS_IN_YEAR)


def legacy_payment(person, period, parameters, payment, federal):
    # Prior Title 469, pp. 125-126. Recompute without the essential
    # person's needs and income if no budgetary need remains.
    if period.start.date.isoformat() >= "2022-06-06":
        return payment
    recalculate = (_approved_total(person, period) > 0) & (payment + federal <= 0)
    if not np.any(recalculate):
        return payment
    p = parameters(period).gov.states.ne.dhhs.aabd
    need = independent_need(person, period, p, exclude_essential=True) / (
        100 * MONTHS_IN_YEAR
    )
    need = where(person("ne_aabd_couple_rate_applies", period), need / 2, need)
    remaining = payment + extra_income(person, period, parameters)
    grouped = person("ne_aabd_standard_of_need", period)
    return where(recalculate, remaining - grouped + need, payment)
