from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable
from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_assistance_unit_size import (
    get_wa_left_out_for_school,
    get_wa_pregnancy_partner,
    get_wa_ssi_applies,
)
from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
    _wa_cash_income_eligible,
)
from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_demographic_eligible import (
    get_wa_too_old_for_part_time_school,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    linked_child_count,
)


def _entries(person, name, year):
    """1 for an entered yes, 0 for an entered no and -1 without an entry.

    An entry for one person stores false for everybody without one. The
    situation shows who has an entry. Without rows, the values were set for
    everybody.
    """
    simulation = person.simulation
    if not has_input_for_period(simulation, name, year):
        return np.full(person.count, -1)
    value = person(name, year).astype(int)
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    entered = []
    for row in ((situation or {}).get("people") or {}).values():
        entry = row.get(name)
        if isinstance(entry, dict):
            entry = entry.get(str(year), entry.get(year.start.year))
        entered.append(entry is not None)
    if not any(entered) or person.count % len(entered):
        return value
    own = np.tile(entered, person.count // len(entered))
    return where(own | (value == 1), value, -1)


def _filers(person, year, parameters, candidate):
    """The adults who file each return, whatever other homes enter.

    Once anybody in the calculation enters is_tax_unit_head or
    is_tax_unit_spouse, everybody without an entry reads as false. So this
    uses only the entries of the return's own members. A missing filer
    follows the rules of those two variables: the oldest adult, from a
    couple if there is one, and the head's partner, or else the next-oldest
    adult who can't be the head's qualifying child by age or disability.
    If every candidate declines the head role, the oldest can still file.
    A grown child can care for the younger child unless the first filer's
    count identifies another child beyond those linked by ID.
    """
    head = _entries(person, "is_tax_unit_head", year)
    spouse = _entries(person, "is_tax_unit_spouse", year)
    tax_unit = person.tax_unit
    unit = tax_unit.reference_entity.members_entity_id
    marriage = person.marital_unit
    marital_unit = marriage.reference_entity.members_entity_id
    pair = marriage.nb_persons() == 2
    separated = person("is_separated", year)
    age = person("age", year)

    known_head = head == 1
    known_spouse = (spouse == 1) & ~known_head
    has_head = tax_unit.any(known_head)

    together = candidate & ~separated
    joint = (
        pair
        & (marriage.sum(together) == 2)
        & (marriage.min(unit) == marriage.max(unit))
    )
    pool = where(tax_unit.any(joint), joint, candidate) & ~known_spouse
    # If all of them say no, the oldest still files.
    open_pool = pool & (head != 0)
    pool = where(tax_unit.any(open_pool), open_pool, pool)
    oldest = person.get_rank(tax_unit, -age, pool) == 0
    first = where(has_head, known_head, pool & oldest)

    p = parameters(year).gov.irs.dependent.ineligible_age
    age_limit = where(person("is_full_time_student", year), p.student, p.non_student)
    first_age = tax_unit.max(where(first, age, 0))
    may_be_claimed = ((age < age_limit) & (age < first_age)) | person(
        "is_permanently_and_totally_disabled", year
    )
    parent1, parent2 = co_resident_parent_indices(person, year)
    # A co-resident parent may head a different return.
    unnamed_child = (
        person("own_children_in_household", year) - linked_child_count(person, year)
    ) > 0
    child_of_first = (
        (parent1 >= 0)
        & first[parent1]
        & (unit[parent1] == unit)
        & unnamed_child[parent1]
    ) | (
        (parent2 >= 0)
        & first[parent2]
        & (unit[parent2] == unit)
        & unnamed_child[parent2]
    )
    others = candidate & ~first & ~child_of_first
    first_marital_unit = tax_unit.max(where(first, marital_unit, -1))
    partner = others & pair & (marital_unit == first_marital_unit)
    others = where(tax_unit.any(partner), partner, others & ~may_be_claimed)
    second = others & (person.get_rank(tax_unit, -age, others) == 0)
    # Choose first, so that a no doesn't make another adult the spouse.
    second &= (spouse != 0) & ~tax_unit.any((first | second) & separated)
    second = where(tax_unit.any(known_spouse), known_spouse, second)
    filer = first | second
    # Roles entered for every member of the return name its filers.
    role = person("tax_unit_role_input", year)
    roles = role.possible_values
    entered = (role == roles.HEAD) | (role == roles.SPOUSE)
    return candidate & where(tax_unit("tax_unit_roles_supplied", year), entered, filer)


def _is_caretaker(person, period, parameters, children, adult):
    """Use parent links, a count of own children or the adults on the return."""
    year = period.this_year
    first, second = co_resident_parent_indices(person, year)
    # A child's IDs may name absent parents, as for siblings living
    # together. We then assume the adults filing for the child give care.
    linked = (first >= 0) | (second >= 0)
    age = person("age", year)
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    marriage = person.marital_unit
    marital_unit = marriage.reference_entity.members_entity_id
    couple = (marriage.nb_persons() == 2) & ~marriage(
        "is_couple_inferred_from_ages", year
    )

    # Only entered dependents are informative: the default marks everyone
    # but the filers.
    candidate = adult.copy()
    if has_input_for_period(person.simulation, "is_tax_unit_dependent", year):
        candidate &= ~person("is_tax_unit_dependent", year)
    filer = _filers(person, year, parameters, candidate)

    # Inferred tax roles alone do not establish a marriage.
    entered_roles = person.tax_unit("tax_unit_roles_supplied", year) | (
        has_input_for_period(person.simulation, "is_tax_unit_head", year)
        and has_input_for_period(person.simulation, "is_tax_unit_spouse", year)
    )
    # A child can name one parent, or nobody, and live with an adult who
    # reports more own children than the ids name.
    unmatched = person("own_children_in_household", year) - linked_child_count(
        person, year
    )
    blank_id = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    # An unmatched count need not refer to this child. A grown child
    # without parent IDs can also account for it. Only people who don't
    # qualify a caretaker matter: if the count is higher than their number,
    # it refers to at least one child who does.
    unnamed = ~has_parent_ids(person, year)
    possible = np.zeros(person.count, dtype=int)
    for other in group_member_indices(person.household):
        possible += (
            (other >= 0)
            & unnamed[other]
            & ~children[other]
            & (age >= age[other] + PARENT_AGE_GAP)
        )

    index = np.arange(person.count)
    caretaker = np.zeros(person.count, dtype=bool)
    filing_for_child = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        parent = (first[member] == index) | (second[member] == index)
        # An absent parent doesn't displace a resident stepparent.
        one_parent = (first[member] >= 0) ^ (second[member] >= 0)
        named = np.maximum(first[member], second[member])
        married = couple & (marital_unit == marital_unit[named])
        joint_filers = (
            entered_roles
            & (tax_unit == tax_unit[named])
            & ((head & spouse[named]) | (spouse & head[named]))
            & candidate
            & candidate[named]
        )
        parent |= (
            one_parent
            & adult
            & adult[named]
            & (married | (blank_id[member] & joint_filers))
        )
        parent |= (
            (unmatched > possible)
            & blank_id[member]
            & (age >= age[member] + PARENT_AGE_GAP)
        )
        same_return = tax_unit == tax_unit[member]
        qualifies = (member >= 0) & (member != index) & children[member]
        caretaker |= qualifies & parent
        filing_for_child |= qualifies & ~linked[member] & same_return & filer

    # A responsible spouse can file separately (WAC 388-454-0010(1)(b)).
    unit = person.spm_unit.reference_entity.members_entity_id
    same_unit = marriage.min(unit) == marriage.max(unit)
    spouse_cares = adult & couple & same_unit & marriage.any(filing_for_child)
    return caretaker | filing_for_child | spouse_cares


class wa_sfa_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Washington State Family Assistance eligible"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-400-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-400-0010",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-408-0015",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-454-0010",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-408-0020",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-424-0015",
        "https://www.dshs.wa.gov/income-special-types",
    )

    def formula(spm_unit, period, parameters):
        # Pathway A: qualified alien in the 5-year bar or a resident with a listed
        # nonqualified status (WAC 388-400-0010(2)(a)-(b)). Somebody on SSI isn't
        # in the unit (WAC 388-408-0020(1)(d)), so that person's status doesn't count.
        person = spm_unit.members
        in_unit = ~get_wa_ssi_applies(
            person, period, parameters
        ) & ~get_wa_left_out_for_school(person, period, parameters)
        sfa = person("wa_sfa_immigration_status_eligible", period)
        tanf = person("wa_tanf_immigration_status_eligible", period)
        year = period.this_year
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        student = person("is_in_secondary_school", year)
        age = person("age", year)
        child = (age < where(student, p.student, p.non_student)) & ~(
            get_wa_too_old_for_part_time_school(person, period, parameters)
        )
        # A child on SSI can qualify a caretaker without receiving a grant.
        caretaker = _is_caretaker(
            person, period, parameters, child & (sfa | tanf), age >= p.non_student
        )
        # In a one-person unit the demographic test below, including an
        # entered result, can only refer to that person.
        alone = person.spm_unit.nb_persons() == 1
        basis = child | person("is_pregnant", period) | caretaker | alone
        has_sfa_eligible_immigrant = spm_unit.any(sfa & in_unit & basis)
        partner = get_wa_pregnancy_partner(person, period, parameters)
        has_tanf_eligible_immigrant = spm_unit.any(tanf & in_unit & ~partner)
        immigration_pathway = has_sfa_eligible_immigrant & ~has_tanf_eligible_immigrant

        # Pathway B: 19-20 year old student, per WAC 388-400-0010(2)(c) and
        # the caretaker relative of such a student per (2)(d). Caretakers
        # are covered automatically because the student's presence in the
        # SPM unit makes the whole unit demographically eligible.
        has_19_20_student = (
            add(spm_unit, period, ["wa_sfa_student_pathway_eligible"]) > 0
        )
        tanf_eligible = spm_unit("wa_tanf_eligible", period)
        student_pathway = has_19_20_student & ~tanf_eligible

        tanf_demographic_eligible = spm_unit("wa_tanf_demographic_eligible", period)
        demographic_eligible = tanf_demographic_eligible | has_19_20_student

        show_all = spm_unit("wa_show_all_cash_assistance_programs", period)
        # Read wa_tanf_income_eligible unconditionally so overrides/reforms on
        # it propagate to SFA, while extending the student earnings disregard
        # to 19-20 year old SFA students.
        tanf_income_eligible = spm_unit("wa_tanf_income_eligible", period)
        if has_input_for_period(
            spm_unit.simulation, "wa_tanf_income_eligible", period
        ) or reform_changed_variable(
            spm_unit.simulation.tax_benefit_system, "wa_tanf_income_eligible", period
        ):
            income_eligible = tanf_income_eligible
        else:
            income_eligible = _wa_cash_income_eligible(
                spm_unit,
                period,
                parameters,
                spm_unit.members("wa_sfa_student_earnings_exempt", period),
                spm_unit("wa_sfa_countable_income", period),
            )
        resources_eligible = spm_unit("wa_tanf_resources_eligible", period)
        return (
            demographic_eligible
            & (immigration_pathway | student_pathway | show_all)
            & income_eligible
            & resources_eligible
        )
