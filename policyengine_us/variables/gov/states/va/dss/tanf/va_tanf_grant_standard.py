from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)
from policyengine_us.variables.gov.states.va.dss.tanf.eligibility.va_tanf_child_immigration_eligible import (
    _can_be_parent,
    _entered_couple,
    _entered_zero_children,
    _share_a_parent,
)


def standard_unit_size(spm_unit, period):
    size = spm_unit("va_tanf_unit_size", period)
    if period.start < (2018, 10, 1):
        return size
    exclude = spm_unit("va_tanf_has_nonparticipating_relative", period.this_year)
    # §§302.7 D.1 and 302.4: an explicit nonparticipant remains outside
    # even when another adult receives SSI. Without an entry the relative
    # can be the caretaker in that adult's place.
    entered = reported(
        spm_unit, "va_tanf_has_nonparticipating_relative", period.this_year
    )
    person = spm_unit.members
    left_out = ~person("va_tanf_unit_member", period)
    child = person("va_tanf_is_dependent_child", period)
    # §302.7 E.2 already leaves out a relative on SSI. Without parent
    # IDs, keep the prior result when an adult is already out.
    year = period.this_year
    parents = np.zeros(person.count, dtype=bool)
    for slot in co_resident_parent_indices(person, year):
        parents[slot[child & (slot >= 0)]] = True
    still_counted = (
        entered & spm_unit.any(parents) & spm_unit.any(~left_out & ~child & ~parents)
    )
    return where(
        exclude & (still_counted | ~spm_unit.any(left_out & ~child)), size - 1, size
    )


class va_tanf_has_nonparticipating_relative(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    defined_for = StateCode.VA
    label = "Virginia TANF unit includes a nonparticipating grandparent or stepparent"
    documentation = (
        "With several children, each must identify the same sole resident "
        "parent alongside the same grandparent or stepparent without income. "
        "Enter false for a relative approved as an essential person (§302.6)."
    )
    reference = (
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter295/section30/",
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=8",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        months = period.get_subperiods(MONTH)
        child = person("va_tanf_is_dependent_child", months[0])
        relative = _linked_relative(person, period, child)
        if not np.any(relative):
            return spm_unit.any(relative)

        # Sections 302.1–302.8. Leave allocation and deeming unresolved if
        # the other adult has income at any point during the year. Check
        # each source separately so a loss cannot cancel another receipt.
        for month in months:
            sources = parameters(month).gov.hhs.tanf.cash.income.sources
            # §305.4 A.37. Match the annual cents in the source and
            # the monthly gross total before testing for other income.
            gross = person("tanf_gross_unearned_income", month)
            if month.start >= (2024, 7, 1):
                p = parameters(month).gov.states.va.dss.tanf.income
                interest = person("interest_income", period).astype(np.float64)
                cents = np.rint(interest * 100)
                limit = p.small_interest_limit * MONTHS_IN_YEAR * 100
                exempt = where((cents > 0) & (cents < limit), cents, 0)
                gross = (
                    np.rint(gross.astype(np.float64) * MONTHS_IN_YEAR * 100) - exempt
                )
            relative &= gross == 0
            for source in (*sources.earned, *sources.unearned):
                if source == "interest_income" and month.start >= (2024, 7, 1):
                    relative &= cents == exempt
                else:
                    relative &= add(person, month, [source]) == 0
            for name in (
                "tanf_gross_earned_income",
                "ssi",
            ):
                relative &= person(name, month) == 0
            changed = person("va_tanf_is_dependent_child", month) != child
            relative &= ~person.spm_unit.any(changed)
            if not np.any(relative):
                break
        return spm_unit.any(relative)


def _linked_relative(person, year, dependent):
    # Work at each child's row until the other adult has been identified.
    first, second = co_resident_parent_indices(person, year)
    parent = np.maximum(first, second)
    adult = person("is_adult", year) & ~dependent
    children = person.spm_unit.sum(dependent)
    unit = person.spm_unit.reference_entity.members_entity_id
    home = person.household.reference_entity.members_entity_id
    child = (
        dependent
        & (person.spm_unit.nb_persons() == children + 2)
        & (person.spm_unit.sum(adult) == 2)
        & ((first >= 0) ^ (second >= 0))
        & adult[parent]
        & (unit[parent] == unit)
    )
    result = np.zeros(person.count, dtype=bool)
    if not np.any(child):
        return result
    row = np.arange(person.count)
    other = np.full(person.count, -1)
    for member in group_member_indices(person.spm_unit):
        other = where(
            (member != row) & (member != parent) & (member >= 0) & adult[member],
            member,
            other,
        )
    ids = person("person_id", year)
    one, two = person("parent_1_id", year), person("parent_2_id", year)
    self_link = (ids != 0) & ((one == ids) | (two == ids))
    child &= (
        (other >= 0)
        & (home[other] == home)
        & ~person.spm_unit.any(self_link)
        & ((one == 0) | (one != ids[other]))
        & ((two == 0) | (two != ids[other]))
        & ~_share_a_parent(person, year, row, parent)
    )
    for slot in (first, second):
        child &= (slot[parent] != row) & (slot[other] != row) & (slot[other] != parent)
    grandparent = (first[parent] == other) | (second[parent] == other)
    couple = _entered_couple(person, year)
    marriage = person.marital_unit.reference_entity.members_entity_id
    married = couple[parent] & couple[other] & (marriage[parent] == marriage[other])
    both_named = (one != 0) & (two != 0) & (one != two)
    counts = (
        person("own_children_in_household", year)[parent] >= children
    ) & _entered_zero_children(person, year)[other]
    step = married & (both_named | counts) & _can_be_parent(person, year, other)
    # Manual §302.3(1) includes the spouse of an incapacitated parent.
    step &= ~person("is_disabled", year)[parent]
    proven = child & ((grandparent & ~married) | step)
    # Every child must show the same parent beside the same other adult.
    unit_of = person.spm_unit
    proven &= ~unit_of.any(dependent & ~proven)
    proven &= unit_of.max(where(dependent, parent, -1)) == unit_of.min(
        where(dependent, parent, person.count)
    )
    result[other[proven]] = True
    return result


class va_tanf_grant_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "VA TANF grant standard"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfx2fview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=51"

    def formula(spm_unit, period, parameters):
        unit_size = standard_unit_size(spm_unit, period)
        return grant_standard(spm_unit, period, parameters, unit_size)


def grant_standard(spm_unit, period, parameters, unit_size):
    p = parameters(period).gov.states.va.dss.tanf
    p_grant_standard = p.payment.grant_standard
    ceiling = clip(unit_size, 1, p.max_unit_size)
    additional = max_(unit_size - ceiling, 0)

    county = spm_unit.household("county_str", period)
    if_group3 = np.isin(county, p.localities.group3)
    main = where(
        if_group3,
        p_grant_standard.group3.main[ceiling],
        p_grant_standard.group2.main[ceiling],
    )
    addition = where(
        if_group3,
        p_grant_standard.group3.addition,
        p_grant_standard.group2.addition,
    )

    amount = main + additional * addition
    # The tables hold the printed Section 304, Appendix 2 standards from
    # July 2020. Earlier periods scale the July 2020 standards by the
    # standard multiplier, which is below 1 only before July 2020.
    return where(unit_size > 0, amount * min_(p.standard_multiplier, 1), 0)
