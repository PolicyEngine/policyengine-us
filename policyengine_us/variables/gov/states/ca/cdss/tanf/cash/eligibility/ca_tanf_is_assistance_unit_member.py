from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import without_railroad_lump_sums
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.ca_tanf_grant_before_minimum import (
    drop_cents,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    family_roles,
    nonparent_relatives,
    outside_family,
    share_parent,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_maximum_payment import (
    table_amount,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)

HALF_CENT = 0.005


def outside_relatives(person, period, child):
    """Leave out the grown siblings, grandparents, aunts and uncles of the children.

    MPP 82-820.3 includes none of them, and 42-101 ends childhood at 18 or, in
    secondary school, at 19. Parent ids must show the relation, and every child
    must name a parent in the SPM unit. A presumed parent isn't evidence.
    """
    unit = person.spm_unit.reference_entity.members_entity_id
    links = [
        where((index >= 0) & (unit[index] == unit), index, -1)
        for index in co_resident_parent_indices(person, period)
    ]

    def parents_of(people):
        named = np.zeros(person.count, dtype=bool)
        for index in links:
            named[index[people & (index >= 0)]] = True
        return named

    parent = parents_of(child)
    grandparent = parents_of(parent)
    has_link = np.zeros(person.count, dtype=bool)
    shares_parent = np.zeros(person.count, dtype=bool)
    for index in links:
        has_link |= index >= 0
        shares_parent |= (index >= 0) & (parent | grandparent)[index]
    # A parent's sibling can also name a parent who doesn't live here.
    first = person("parent_1_id", period)
    second = person("parent_2_id", period)
    row = np.arange(person.count)
    for other in group_member_indices(person.spm_unit):
        sibling = share_parent(first, second, other)
        shares_parent |= (other >= 0) & (other != row) & parent[other] & sibling
    has_own_child = person("is_parent", period) | (
        person("own_children_in_household", period) > 0
    )
    relative = grandparent | (shares_parent & ~has_own_child)
    protected = (
        person("ca_tanf_parent_or_spouse", period)
        | person("is_grandparent_raising_grandchild", period)
        | person("is_pregnant", period)
    )
    every_child_linked = ~person.spm_unit.any(child & ~has_link)
    return every_child_linked & relative & ~child & ~protected


def receives_ssi_or_ssp(person, period):
    # MPP 44-101 treats a nonrecurring lump sum as property, and SSI spreads a
    # railroad lump sum over the year, so test receipt without the award.
    without_awards = without_railroad_lump_sums(person, period)
    receives_ssi = (without_awards("ssi", period) > 0) | (
        add(person, period, ["receives_ssi"]) > 0
    )
    return receives_ssi | (without_awards("ca_state_supplement_person", period) > 0)


def relatives_left_out(person, period, parameters, child):
    """Leave out a relative with whom the children would get less.

    A relative who raises the children in place of the parents is in the unit
    only on request (MPP 82-828.21). The county describes the unit that gives the
    most aid "considering the income" of each such person (82-828.121).
    """
    relative = nonparent_relatives(person, period, child)
    if not relative.any():
        return relative
    eligible = person("ca_tanf_immigration_status_eligible_person", period)
    aided = child & ~receives_ssi_or_ssp(person, period)
    children = person.spm_unit.sum(aided).astype(int)
    eligible_children = person.spm_unit.sum(aided & eligible)
    # As in the grant, members without an eligible status take their share away.
    share_without = eligible_children / max_(children, 1)
    share_with = (eligible_children + eligible) / (children + 1)
    region1 = person.household("ca_tanf_region1", period)
    sources = parameters(period).gov.states.ca.cdss.tanf.cash.exempt
    qualifies = add(person, period, sources) > 0
    pregnant = eligible & person("is_pregnant", period)
    unaided = np.ones(person.count, dtype=bool)
    gain = np.zeros(person.count)
    for month in period.get_subperiods(MONTH):
        p = parameters(month).gov.states.ca.cdss.tanf.cash
        # MPP 44-315.34 rounds net nonexempt income to the next lower dollar.
        income = person("ca_tanf_own_countable_income", month)
        monthly_income = drop_cents(income * MONTHS_IN_YEAR)
        # With the relative unaided, the children get the higher table (89-110.23).
        without = table_amount(p.monthly_payment, region1, children, unaided)
        maximum = table_amount(p.monthly_payment, region1, children + 1, qualifies)
        grant = share_with * (maximum - monthly_income)
        grant = max_(grant + pregnant * p.special_needs.pregnancy, 0)
        gain += grant - share_without * without
    return relative & (gain < -HALF_CENT)


class ca_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "California CalWORKs assistance unit member"
    definition_period = YEAR
    default_value = True
    defined_for = StateCode.CA
    reference = (
        # PDF pages 16, 19, 20
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=16",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=19",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/4EAS.pdf#page=43",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=48",
    )

    def formula(person, period, parameters):
        # Per MPP 82-832.1(d), a person who receives SSI/SSP is excluded from
        # the assistance unit by law, and per MPP 44-133.21 their aid payment
        # and income are left out of the AU's income and grant computation.
        # Reported receipt (receives_ssi) also excludes, covering people the
        # model computes as $0. The California state supplement covers
        # people paid SSP without a federal SSI payment.
        # NOTE: CalWORKs is computed annually, so an ssi or state supplement
        # amount in any month excludes the person for the whole year. A yearly
        # read of the monthly receives_ssi flag gives December alone.
        child, parent, _, _, claimed_grandparent = family_roles(
            person, period, parameters
        )
        outside = outside_family(person, period, child, parent) | claimed_grandparent
        outside |= outside_relatives(person, period, child)
        outside |= relatives_left_out(person, period, parameters, child)
        return ~(receives_ssi_or_ssp(person, period) | outside)
