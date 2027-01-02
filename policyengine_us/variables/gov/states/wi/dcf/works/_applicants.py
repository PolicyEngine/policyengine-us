from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    household_has_parent_ids,
    household_member_indices,
)


def reported_values(person, name, period, collection="people"):
    # Core fills missing booleans with False. Only an explicit answer for
    # this person can override the custody or school attendance proxy.
    sim = person.simulation
    situation = getattr(sim, "situation_input", None) or getattr(
        sim, "_ltss_builder_input", None
    )
    people = situation.get(collection, {}) if situation else {}
    if not people or person.count % len(people):
        return np.full(person.count, None, dtype=object)
    answers = []
    for inputs in people.values():
        value = inputs.get(name)
        if isinstance(value, dict):
            key = period.start.year if period == period.this_year else str(period)
            value = value.get(str(period), value.get(key))
        elif value is not None:
            default = getattr(sim, "_ltss_builder_default_period", None)
            if default is not None and not str(default).startswith(str(period)):
                value = None
        answers.append(value)
    # Axes repeat the original people in order.
    return np.tile(np.asarray(answers, dtype=object), person.count // len(people))


def unit_values(spm_unit, name, period, calculate):
    # A monthly or annual unit input bypasses the formula for every household.
    # Keep explicit values (including zero) and fill only the missing units.
    values = spm_unit(name, period)
    reported = np.not_equal(reported_values(spm_unit, name, period, "spm_units"), None)
    annual = reported_values(spm_unit, name, period.this_year, "spm_units")
    reported |= np.not_equal(annual, None)
    if not np.any(reported) or np.all(reported):
        return values
    return where(reported, values, calculate())


def earnings_and_profit(person, period, parameters):
    name = "tanf_gross_earned_income"
    earnings = person(name, period)
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    wages = add(person, period, sources)
    year = period.this_year
    reported = np.not_equal(reported_values(person, name, period), None)
    annual = np.not_equal(reported_values(person, name, year), None)
    if np.any(reported | annual):
        earnings = where(reported | annual, earnings, wages)
    own_total = np.rint(earnings.astype(np.float64) * 100) != np.rint(
        wages.astype(np.float64) * 100
    )
    # A report that repeats the listed sources says nothing about profit.
    # A distinct month establishes a total for this person's reported
    # months unless a full year of reports reconciles to the sources.
    if np.any(reported):
        yearly_cents = np.zeros(person.count, dtype=np.float64)
        for source in sources:
            yearly_cents += np.rint(person(source, year).astype(np.float64) * 100)
        distinct = np.zeros(person.count, dtype=bool)
        complete = np.ones(person.count, dtype=bool)
        reported_cents = np.zeros(person.count, dtype=np.float64)
        for month in year.get_subperiods(MONTH):
            entries = reported_values(person, name, month)
            present = np.not_equal(entries, None)
            amounts = where(present, entries, 0).astype(np.float64)
            # Compare before rounding a twelfth of the annual sources.
            cents = np.rint(amounts * 100)
            difference = np.abs(cents * MONTHS_IN_YEAR - yearly_cents)
            distinct |= present & (difference >= MONTHS_IN_YEAR)
            complete &= present
            reported_cents += cents
        # Allow up to one cent per month across a complete year.
        matches_year = np.abs(reported_cents - yearly_cents) <= MONTHS_IN_YEAR
        distinct &= ~(complete & matches_year)
        own_total = where(reported, distinct, own_total)
    # Manual 3.2.7.4 counts gross receipts. Use positive profits as proxies
    # without offsetting one business's income with another's loss.
    profit = max_(person("farm_operations_income", period), 0) + max_(
        person("partnership_s_corp_income", period), 0
    )
    return earnings, where(own_total, 0, profit)


def reported_false(person, name, period):
    return np.equal(reported_values(person, name, period), False)


def dependent_children(person, period, parameters):
    p = parameters(period).gov.states.wi.dcf.works.eligibility.child_age_limit
    year = period.this_year
    age = person("age", year)
    # K-12 imputation stops at 17. Use secondary enrollment as a proxy
    # for full-time attendance unless this student reports otherwise.
    student = person("is_in_secondary_school", year) & person(
        "wi_works_expected_to_finish_school", year
    )
    student &= ~reported_false(person, "is_full_time_student", year)
    return (age >= 0) & (age < where(student, p.student, p.non_student))


def custodial_parent_indices(person, year):
    # Shared links can include a stepparent or a parent without legal custody.
    first, second = co_resident_parent_indices(person, year)
    return (
        where(person("wi_works_parent_1_has_custody", year), first, -1),
        where(person("wi_works_parent_2_has_custody", year), second, -1),
    )


def has_linked_child(person, year, children):
    result = np.zeros(person.count, dtype=bool)
    for parent in custodial_parent_indices(person, year):
        result[parent[children & (parent >= 0)]] = True
    return result


def claims_co_resident_child(person, period, children):
    year = period.this_year
    dependent = children & person("is_tax_unit_dependent", year)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    has_dependent = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        has_dependent |= (
            (member >= 0) & (tax_unit[member] == tax_unit) & dependent[member]
        )
    return has_dependent & person("is_tax_unit_head_or_spouse", year)


def custodial_applicants(person, period, parameters):
    year = period.this_year
    children = dependent_children(person, period, parameters)
    custodial = person("wi_works_custodial_parent", period)
    use_claimant = ~household_has_parent_ids(person, year) & ~person.spm_unit.any(
        custodial
    )
    return custodial | (
        use_claimant
        & ~reported_false(person, "is_parent", year)
        & ~reported_false(person, "wi_works_custodial_parent", period)
        & person.spm_unit.any(children)
        & claims_co_resident_child(person, period, children)
    )


def qualified_applicants(person, period):
    year = period.this_year
    on_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
    # The state's ordinary supplement follows federal SSI. Read reported
    # amounts for state-only recipients, including in years before SSP is modeled.
    for payment in ("wi_ssp", "wi_ssp_regular", "wi_ssi_e"):
        if has_input_for_period(person.simulation, payment, period):
            on_ssi |= person(payment, period) > 0
    on_ssdi = person("wi_works_receives_ssdi", period)
    return (
        person("is_adult", year)
        & person("wi_works_immigration_status_eligible", year)
        & ~on_ssi
        & ~on_ssdi
    )


def arp_applicants(person, period, placement, custodial, qualified):
    if not placement.arp_available:
        return np.zeros(person.count, dtype=bool)
    year = period.this_year
    married = (person.marital_unit.nb_persons() > 1) | person("is_separated", year)
    if has_input_for_period(person.simulation, "tax_unit_married", year):
        married |= person("is_tax_unit_head_or_spouse", year) & person.tax_unit(
            "tax_unit_married", year
        )
    # A reported married filing status can identify a spouse who lives elsewhere.
    # Computing it requires federal exemptions missing in early W-2 years.
    if has_input_for_period(person.simulation, "filing_status", year):
        status = person.tax_unit("filing_status", year)
        married |= person("is_tax_unit_head_or_spouse", year) & (
            (status == status.possible_values.JOINT)
            | (status == status.possible_values.SEPARATE)
        )
    return (
        person("is_pregnant", period)
        & (
            person("current_pregnancy_month", period)
            >= placement.arp_pregnancy_month_threshold
        )
        & person("wi_works_verified_at_risk_pregnancy", period)
        & qualified
        & ~custodial
        & ~married
    )


def cmc_applicants(person, period, parameters, placement, custodial, qualified):
    year = period.this_year
    age = person("age", year)
    infants = (age >= 0) & (age * WEEKS_IN_YEAR <= placement.cmc_infant_age_limit)
    # Without IDs, the parent's own children must include an infant if
    # every dependent in the unit is an infant.
    children = dependent_children(person, period, parameters)
    only_infants = person.spm_unit.any(infants) & ~person.spm_unit.any(
        children & ~infants
    )
    has_infant = where(
        household_has_parent_ids(person, year),
        has_linked_child(person, year, infants),
        claims_co_resident_child(person, period, infants)
        | (person("is_parent", year) & only_infants),
    )
    applicant = has_infant & custodial & qualified
    if not placement.cmc_excludes_other_group_adult:
        return applicant

    bars_cmc = person("is_adult", year) & (
        (custodial & qualified)
        | person("wi_works_in_unsubsidized_employment", period)
        | person("wi_works_in_employment_position", period)
    )

    # A dependent can also be an adult, including an 18-year-old
    # full-time student who is expected to finish before age 19.
    blocked = where(
        household_has_parent_ids(person, year),
        has_linked_child(person, year, children & bars_cmc),
        person.spm_unit.any(children & bars_cmc),
    )
    return (
        applicant & ~blocked & ~other_parent_or_spouse(person, year, children, bars_cmc)
    )


def other_parent_or_spouse(person, year, children, condition, *, outside_unit=False):
    """Match co-resident spouses and the two parents of a dependent child."""
    row = np.arange(person.count)
    home = person.household.reference_entity.members_entity_id
    unit = person.spm_unit.reference_entity.members_entity_id

    def matches(parent, other):
        match = (parent >= 0) & (other >= 0) & (parent != other)
        if outside_unit:
            match &= unit[parent] != unit[other]
        return match & (home[parent] == home[other]) & condition[other]

    found = np.zeros(person.count, dtype=bool)
    for spouse in group_member_indices(person.marital_unit):
        found |= matches(row, spouse)
    first, second = custodial_parent_indices(person, year)
    for parent, other in ((first, second), (second, first)):
        found[parent[children & matches(parent, other)]] = True
    return found


def split_family_pairs(person, year, children):
    """Pair each parent with a co-resident spouse or coparent outside their unit."""
    first, second = custodial_parent_indices(person, year)
    unit = person.spm_unit.reference_entity.members_entity_id
    shared = children & (first >= 0) & (second >= 0) & (unit[first] != unit[second])
    parents = [first[shared], second[shared]]
    others = [second[shared], first[shared]]
    home = person.household.reference_entity.members_entity_id
    for spouse in group_member_indices(person.marital_unit):
        split = (spouse >= 0) & (home == home[spouse]) & (unit != unit[spouse])
        parents.append(np.flatnonzero(split))
        others.append(spouse[split])
    return np.concatenate(parents), np.concatenate(others)


def selected_coparents(person, period, children, candidates, pairs, parameters):
    """Choose one applicant across units, breaking hours ties by child then ID."""
    parent, other = pairs
    both = candidates[parent] & candidates[other]
    if not np.any(both):
        return candidates

    parent, other = parent[both], other[both]
    from policyengine_us.variables.gov.states.wi.dcf.works.wi_works_unsubsidized_hours import (
        payment_hours,
    )

    unit = person.spm_unit.reference_entity
    hours = unit.project(payment_hours(unit, period, parameters))
    identifier = person("person_id", period.this_year)
    with_child = person.spm_unit.any(children)
    tie = where(
        with_child[parent] == with_child[other],
        (identifier[parent] > identifier[other])
        | ((identifier[parent] == identifier[other]) & (parent > other)),
        with_child[other],
    )
    loses = (hours[parent] > hours[other]) | ((hours[parent] == hours[other]) & tie)
    selected = candidates.copy()
    selected[parent[loses]] = False
    return selected
