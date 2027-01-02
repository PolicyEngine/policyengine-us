from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.dhs.tanf.assistance_unit._mt_tanf_case import (
    income_excluded,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    identified_parent,
)


def _is_unrelated_child(person, period, parameters, eligible_child):
    """Children whom manual 201-1 leaves out as unrelated members.

    A false relationship to the head or spouse leaves sibling ties open.
    A parent at home can also bring a family of their own.
    """
    year = period.this_year
    related = person("is_related_to_head_or_spouse", year) | person(
        "mt_tanf_related_child", year
    )
    unrelated = eligible_child & ~related
    if not np.any(unrelated):
        return unrelated
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    unit = person.spm_unit
    # A missing parent could connect half-siblings through an absent parent.
    incomplete = (first == 0) | (second == 0) | (first == second)
    paid = eligible_child & person("mt_tanf_payment_eligible_requirements", period)
    unrelated = unrelated & ~unit.any(eligible_child & incomplete)
    if not np.any(unrelated):
        return unrelated
    resident_1, resident_2 = co_resident_parent_indices(person, year)
    unrelated = unrelated & (resident_1 < 0) & (resident_2 < 0)

    # A second parent may have brought another child into the family.
    spouse = person.marital_unit.nb_persons() == 2
    adult = (person("is_adult", year) | spouse) & ~eligible_child
    adults = unit.sum(adult)
    unit_id = unit.reference_entity.members_entity_id
    pair = eligible_child & related
    # A parent flag can refer to a grown child or a child in another unit.
    has_own_child = np.zeros(person.count, dtype=bool)
    for parent in (resident_1, resident_2):
        in_unit = (parent >= 0) & (unit_id[parent] == unit_id)
        has_own_child[parent[eligible_child & in_unit]] = True
        pair = pair & in_unit & adult[parent]
    married = adult & (person.marital_unit.sum(adult) == 2)
    second_parent = (
        adult
        & ~person("is_tax_unit_head", year)
        & (person("own_children_in_household", year) > 0)
    )
    settled = (adults == 1) | (
        (adults == 2) & (unit.sum(married) == 2) & ~unit.any(pair | second_parent)
    )
    unrelated = unrelated & settled

    # Each newly included sibling can link another through a different
    # absent parent. Unknown IDs never establish a link.
    included = eligible_child & related
    while np.any(unrelated & ~included):
        previous = included
        for member in group_member_indices(unit):
            sibling = (member >= 0) & included[member]
            for parent in (first, second):
                shared = (parent == first[member]) | (parent == second[member])
                included = included | (
                    eligible_child & sibling & (parent != 0) & shared
                )
        if np.array_equal(previous, included):
            break
    unrelated = unrelated & ~included
    is_parent = identified_parent(person, year)
    # An unrelated minor can qualify independently through pregnancy.
    demographic = person("mt_tanf_demographic_eligible_person", period)
    own_case = is_parent | demographic
    # Manual 603-1 requires separate spouse deeming. Keep the existing
    # payment until that calculation covers homes with unrelated children.
    expecting = married & demographic & ~has_own_child
    unrelated = unrelated & ~unit.any(expecting)
    candidates = unrelated & ~own_case & paid
    # Immigration status can prevent payment while income still counts.
    # Check underlying inputs too because some sources filter by kinship.
    counted = unrelated & ~income_excluded(person, period)
    sources = parameters(period).gov.states.mt.dhs.tanf.income.sources
    for source in (
        *sources.earned,
        *sources.unearned,
        "farm_operations_income",
        "partnership_income",
        "partnership_self_employment_net_earnings",
        "farm_rent_income",
        "survivor_benefits",
        "disability_benefits",
        "military_retirement_income",
    ):
        unrelated = unrelated & (person(source, period) == 0)
    # Keeping one child's income but removing another child can put the
    # entire case over the smaller unit's income limit.
    return candidates & ~unit.any(counted & ~unrelated)


class mt_tanf_payment_eligible_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible child for Montana Temporary Assistance for Needy Families (TANF) payment"
    documentation = (
        "From July 2021, excluding a child marked unrelated to the head or "
        "spouse requires two distinct nonzero parent IDs for every eligible "
        "child, including unpaid children. Use mt_tanf_related_child for "
        "Montana relatives whom the IDs and federal entry miss, including "
        "half-siblings, stepsiblings and first cousins. Keep membership "
        "when a related child identifies both resident parents in the unit "
        "or a married spouse who is not a tax unit head reports own children. "
        "Keep minors who qualify through pregnancy. Preserve the payment "
        "for a qualifying pregnant woman living with her spouse if she has "
        "no eligible child of her own in the same unit. Either spouse can "
        "be under 18. Keep the children if an otherwise unrelated child has "
        "a nonzero amount in a checked Montana TANF source or underlying "
        "input. This check includes pregnant minors, and a minor parent "
        "only if the model still treats her as an eligible child. "
        "It excludes children on SSI or in foster care. Changes to cash aid "
        "can affect SNAP and heating assistance."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.208",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF201107012021.pdf#page=1",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        eligible_child = person("mt_tanf_eligible_child", period)
        eligible_requirements = person("mt_tanf_payment_eligible_requirements", period)
        return eligible_child & eligible_requirements

    def formula_2021_07_01(person, period, parameters):
        # Manual 201-1 in this edition took effect on July 1, 2021.
        eligible_child = person("mt_tanf_eligible_child", period)
        eligible_requirements = person("mt_tanf_payment_eligible_requirements", period)
        unrelated = _is_unrelated_child(person, period, parameters, eligible_child)
        return eligible_child & eligible_requirements & ~unrelated
