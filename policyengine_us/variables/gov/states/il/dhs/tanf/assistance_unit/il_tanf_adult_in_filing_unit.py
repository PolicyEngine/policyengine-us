from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    linked_child_count,
)


def _claimed_second_parent(person, period, child):
    """Identify a dependent who shares a qualifying child with a filer."""
    # PM 08-01-07-c: a parent on SSI is always outside the case, and so is
    # a parent whose own disability payment is above the difference between
    # the two payment levels. Social Security of no entered kind, railroad
    # and veterans benefits can be such a payment.
    year = period.this_year
    other_kinds = add(
        person,
        year,
        [
            "social_security_dependents",
            "social_security_dependents_reported",
            "social_security_retirement",
            "social_security_retirement_reported",
            "social_security_survivors",
            "social_security_survivors_reported",
        ],
    )
    # Another home's entry of a calculated amount leaves zero here
    # (policyengine-core#810). Work out the SSI then. If the Social Security
    # total is hidden, the budget can't count it, so the parent stays outside.
    receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
    entered = reported(person, "ssi", period)
    if np.any(entered) and not np.all(entered):
        takes_up = person("takes_up_ssi_if_eligible", year)
        payable = takes_up & (person("ssi_if_takes_up", period) > 0)
        receives_ssi = receives_ssi | (~entered & payable)
    outside = (
        receives_ssi
        | (person("social_security_disability", year) > 0)
        | (person("social_security_disability_reported", year) > 0)
        | ((person("social_security", year) > 0) != (other_kinds > 0))
        | (person("railroad_benefits", year) > 0)
        | (person("veterans_benefits", year) > 0)
    )
    dependent = (
        person("is_tax_unit_dependent", period)
        & ~person("il_tanf_eligible_child", period)
        & ~outside
    )
    filer = person("is_tax_unit_head_or_spouse", period)
    returns = person.tax_unit.reference_entity.members_entity_id
    units = person.spm_unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, period)
    linked = np.zeros(person.count, dtype=bool)
    for parent, other in ((first, second), (second, first)):
        shared = (
            child
            & (parent >= 0)
            & (other >= 0)
            & dependent[parent]
            & filer[other]
            & (returns[parent] == returns[other])
            & (units[parent] == units)
            & (units[other] == units)
        )
        linked[parent[shared]] = True

    # Counts identify a shared child only if both adults cover every
    # possible child at home and nobody in the SPM unit has a parent ID.
    # A parent or grandparent of the filer or spouse is not the child's
    # second parent.
    candidate = (
        dependent
        & ~person("is_parent_of_filer_or_spouse", year)
        & ~person("is_grandparent_of_filer_or_spouse", year)
        & ~person("is_parent_or_grandparent_of_filer_or_spouse", year)
        & ~person.spm_unit.any(has_parent_ids(person, period))
    )
    if not np.any(candidate):
        return linked
    age = person("age_in_month", period)
    own = person("own_children_in_household", period.this_year)
    possible = np.zeros(person.count, dtype=int)
    for member in group_member_indices(person.household):
        possible += (member >= 0) & (age - age[member] >= PARENT_AGE_GAP)
    youngest = person.spm_unit.min(where(child, age, np.inf))
    covers_child = (own > 0) & (own >= possible) & (age - youngest >= PARENT_AGE_GAP)
    for other in group_member_indices(person.spm_unit):
        linked |= (
            candidate
            & covers_child
            & (other >= 0)
            & filer[other]
            & covers_child[other]
            & (returns == returns[other])
            & (np.abs(age - age[other]) < PARENT_AGE_GAP)
        )
    return linked


class il_tanf_adult_in_filing_unit(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Adult in the Illinois TANF filing unit before payment exclusions"
    documentation = (
        "Include both eligible parents living with a dependent child, even "
        "when one claims the other on a tax return. Identify the second "
        "parent from the child's parent IDs. Use both adults' own-child "
        "counts and household ages only if nobody in the SPM unit has a "
        "parent ID, and never for a claimed adult entered as a parent or "
        "grandparent of the filer or spouse. A case can include at most two "
        "adults. "
        "Leave out a "
        "claimed parent on SSI or with Social Security, railroad or veterans "
        "benefits that could be for their own disability. Social Security "
        "entered as retirement, survivors or dependents benefits does not "
        "exclude a parent. "
        "Outside pregnancy-only cases, leave out a sibling past the child age "
        "limit when parent_1_id or parent_2_id links each eligible child to "
        "a parent shared with the sibling who meets payment requirements and "
        "is a filing adult in the same SPM unit. Keep the sibling if pregnant, "
        "if own_children_in_household is positive, or if anyone at home "
        "names the sibling as a parent. Apply the same safeguards to the "
        "sibling's spouse in the same SPM unit. Leave the spouse out too "
        "when a marital unit, joint return or spouse role identifies the "
        "couple. Ages alone do not establish a marriage."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-112.300",  # (a), (b)(1)
        "https://www.dhs.state.il.us/page.aspx?item=13482",  # PM 04-01-02
        "https://www.dhs.state.il.us/page.aspx?item=13484",  # PM 04-01-02-a
        "https://www.dhs.state.il.us/page.aspx?item=13494",  # PM 04-01-04
        "https://www.dhs.state.il.us/page.aspx?item=13502",  # PM 04-01-06
        "https://www.dhs.state.il.us/page.aspx?item=13504",  # PM 04-01-07
        "https://www.dhs.state.il.us/page.aspx?item=13506",  # PM 04-01-07-a
        "https://www.dhs.state.il.us/page.aspx?item=15286",  # PM 08-01-07-c
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        child = person("il_tanf_eligible_child", period)
        # A pregnant foster child neither opens a pregnancy case nor joins one.
        excluded = person("il_tanf_excluded_foster_child", period)
        pregnant_adult = person("is_pregnant", period) & ~child & ~excluded
        # A child on SSI can still qualify the adults for a case.
        qualifying_child = child & person(
            "il_tanf_immigration_status_eligible_person", period
        )
        pregnancy_only = person.spm_unit.any(pregnant_adult) & ~person.spm_unit.any(
            qualifying_child
        )
        # Only the pregnant applicant and her co-resident spouse belong
        # in a pregnancy-only case, even if a parent claims her on a return.
        claimed = _claimed_second_parent(person, period, qualifying_child)
        adult = (person("is_tax_unit_head_or_spouse", period) | claimed) & ~excluded
        limits = parameters(period).gov.states.il.dhs.tanf.age_threshold
        age = person("age_in_month", period)
        past_child_age = where(
            person("is_in_secondary_school", period),
            age > limits.student_dependent,
            age >= limits.minor_child,
        )
        linked_children = linked_child_count(person, period)
        no_own_child = (
            ~person("is_pregnant", period)
            & (person("own_children_in_household", period.this_year) == 0)
            & (linked_children == 0)
        )
        grown_sibling = (
            adult & past_child_age & no_own_child & person.spm_unit.any(child)
        )
        first, second = co_resident_parent_indices(person, period)
        units = person.spm_unit.reference_entity.members_entity_id
        parent = adult & person("il_tanf_payment_eligible_requirements", period)
        caretaker = parent & past_child_age & person.spm_unit.any(qualifying_child)
        rows = np.arange(person.count)
        # Each child can share either qualifying parent with a half-sibling.
        for member in group_member_indices(person.spm_unit):
            caretaker &= (
                (member < 0)
                | ~child[member]
                | (first[member] == rows)
                | (second[member] == rows)
            )
            shared = np.zeros(person.count, dtype=bool)
            for index in (first, second):
                shared |= (
                    (index >= 0)
                    & (units[index] == units)
                    & parent[index]
                    & ((index == first[member]) | (index == second[member]))
                )
            grown_sibling &= (member < 0) | ~child[member] | shared
        # PM 04-01-02 and 04-01-04. A link from the adult caring for
        # every child does not make that adult's parent a caretaker.
        # Keep possible caretakers if there is another child or spouse link.
        parent_of_caretaker = np.zeros(person.count, dtype=bool)
        for index in (first, second):
            linked = (
                caretaker
                & (index >= 0)
                & (units[index] == units)
                & (age[index] > age)
                & (first[index] != rows)
                & (second[index] != rows)
            )
            parent_of_caretaker[index[linked]] = True
        grandparent = (
            adult
            & past_child_age
            & ~person("is_pregnant", period)
            & (person("own_children_in_household", period.this_year) == 0)
            & (linked_children == 1)
            & parent_of_caretaker
            & ~person.tax_unit.any(child)
            & ~person.tax_unit.any(caretaker)
            & ~person.marital_unit.any(caretaker)
        )
        couple = (person.marital_unit.nb_persons() == 2) & ~person.marital_unit(
            "is_couple_inferred_from_ages", period.this_year
        )
        sibling_unit = person.marital_unit.max(where(grown_sibling, units, -1))
        siblings_spouse = adult & couple & (sibling_unit == units) & no_own_child
        adult = where(
            pregnancy_only,
            person.marital_unit.any(pregnant_adult),
            adult & ~grown_sibling & ~siblings_spouse & ~grandparent,
        )
        adult = adult & ~excluded
        # 89 Ill. Adm. Code 112.300(a) allows two adults. If the claimed
        # parent would be the third, the case stays as it is without them.
        crowded = person.spm_unit.sum(adult) > 2
        return adult & ~(claimed & crowded)
