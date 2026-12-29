from policyengine_us.model_api import *
from policyengine_us.tools.alaska_pfd_inputs import (
    DOMICILE_INPUTS,
    DOMICILE_INPUT_SOURCE,
    STATE_INPUTS,
    STATE_INPUT_SOURCE,
    STATUS_INPUTS,
    STATUS_INPUT_SOURCE,
    supplied_alaska_pfd_inputs,
)
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)


def _alaska_residence(person, period, fallback):
    household = person.household
    in_alaska = fallback
    for alias, rows in supplied_alaska_pfd_inputs(
        household, period, STATE_INPUTS, STATE_INPUT_SOURCE
    ):
        state = household(alias, period)
        if alias == "state_fips":
            is_alaska = state == 2
        elif alias == "state_code_str":
            is_alaska = state == StateCode.AK.name
        else:
            is_alaska = state.decode_to_str() == StateCode.AK.name
        in_alaska = where(rows, is_alaska, in_alaska)
    return in_alaska


def _passes_status_test(status, eligible_statuses, allows_us_domicile):
    # 15 AAC 23.154(a): some nonimmigrant statuses permit U.S. domicile.
    nonimmigrant = status == "NONIMMIGRANT"
    return np.isin(status, eligible_statuses) | (nonimmigrant & allows_us_domicile)


def _eligible_status(person, period, eligible_statuses, allows_us_domicile, fallback):
    eligible = fallback
    for alias, rows in supplied_alaska_pfd_inputs(
        person, period, STATUS_INPUTS, STATUS_INPUT_SOURCE
    ):
        status = person(alias, period).decode_to_str()
        passes = _passes_status_test(status, eligible_statuses, allows_us_domicile)
        eligible = where(rows, passes, eligible)
    return eligible


def _with_eligible_parent(
    person, period, eligible, eligible_through_parent, qualifying_birth
):
    if not eligible_through_parent.any():
        return eligible

    first, second = co_resident_parent_indices(person, period)
    first_id = person("parent_1_id", period)
    second_id = person("parent_2_id", period)
    # A repeated ID resolves only in the first slot. An unmatched distinct
    # ID leaves that parent's eligibility unknown.
    unmatched = ((first_id != 0) & (first < 0)) | (
        (second_id != 0) & (second_id != first_id) & (second < 0)
    )
    one_parent = (first >= 0) ^ (second >= 0)
    minor = person("age", period) < 18
    eligible_adult = eligible & ~minor
    another_adult = person.household.sum(eligible_adult) > eligible_adult
    unknown = ~has_parent_ids(person, period) | unmatched | (one_parent & another_adult)
    eligible = eligible | (eligible_through_parent & unknown)

    # Even two IDs may name a parent and stepparent. Count every other
    # minor except children already linked to this parent.
    remaining = person("own_children_in_household", period) - linked_child_count(
        person, period
    )
    open_slot = minor & ((first_id == 0) | (second_id == 0) | (first_id == second_id))
    possible = (
        person.household.sum(minor) - minor - linked_child_count(person, period, minor)
    )
    identified = minor & (remaining > 0) & (remaining >= possible)
    missing_parent = one_parent & open_slot & ~unmatched
    known = np.maximum(first, second)

    # A chain may start with an independently eligible applicant or one
    # admitted because a parent's status is unknown.
    while True:
        parent_eligible = ((first >= 0) & eligible[first]) | (
            (second >= 0) & eligible[second]
        )
        younger_parent = eligible & identified
        another_parent = (
            person.household.sum(younger_parent)
            - younger_parent
            - younger_parent[known]
        ) > 0
        # The count establishes parenthood, not who adopted the child.
        parent_eligible |= qualifying_birth & missing_parent & another_parent
        newly_eligible = eligible_through_parent & parent_eligible & ~eligible
        if not newly_eligible.any():
            return eligible
        eligible = eligible | newly_eligible


class ak_permanent_fund_dividend_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Alaska Permanent Fund Dividend eligible"
    documentation = (
        "Requires Alaska residence and eligible immigration status in the "
        "dividend year. For a nonimmigrant, reads "
        "ak_nonimmigrant_status_allows_us_domicile. From 2026, supplied annual residence and immigration "
        "history also apply to each applicant. When a row omits that history, "
        "the dividend-year tests apply. A supplied birth year after the "
        "qualifying year disqualifies a child. For a qualifying-year birth, "
        "count distinct nonzero parent IDs within the household. No ID or a "
        "parent living elsewhere leaves the child's result unchanged. One "
        "linked ineligible parent rules out the child unless another adult "
        "qualifies or, for a qualifying-year birth only, an eligible minor's "
        "remaining own-child count identifies the child. With two linked "
        "parents, at least one must qualify. "
        "The same parent rules apply to the immigration timing exception for "
        "adoptees. It has no two-year limit. The model checks the dividend "
        "year and 18 preceding years, regardless of current age. "
        "Use takes_up_ak_permanent_fund_dividend_if_eligible for requirements "
        "such as applying, full-year residence, and allowable absences. "
        "See docs/validation/alaska-pfd.md."
    )
    definition_period = YEAR
    reference = (
        "https://www.akleg.gov/basis/statutes.asp#43.23.005",
        "https://www.akleg.gov/basis/aac.asp#15.23.154",
        "https://pfd.alaska.gov/eligibility/eligibility-requirements",
        "https://pfd.alaska.gov/eligibility/immigration",
        "https://pfd.alaska.gov/application/applying-for-a-child",
    )

    def formula(person, period, parameters):
        resident = person.household("AK", period)
        if not resident.any():
            return resident
        p = parameters(period).gov.states.ak.dor
        status = person("immigration_status", period).decode_to_str()
        return resident & _passes_status_test(
            status,
            p.permanent_fund_dividend_eligible_immigration_statuses,
            person("ak_nonimmigrant_status_allows_us_domicile", period),
        )

    def formula_2026(person, period, parameters):
        simulation = person.simulation
        resident = person.household("AK", period)
        if not has_input_for_period(simulation, "AK", period):
            resident = _alaska_residence(person, period, resident)
        if not resident.any():
            return resident

        p = parameters(period).gov.states.ak.dor
        statuses = p.permanent_fund_dividend_eligible_immigration_statuses
        status = person("immigration_status", period).decode_to_str()
        allows_us_domicile = person("ak_nonimmigrant_status_allows_us_domicile", period)
        current_status = _eligible_status(
            person,
            period,
            statuses,
            allows_us_domicile,
            _passes_status_test(status, statuses, allows_us_domicile),
        )
        qualifying_year = period.last_year
        # Without a person's own answer for the qualifying year, the dividend
        # year's holds.
        answered_no = False
        for alias, rows in supplied_alaska_pfd_inputs(
            person, qualifying_year, DOMICILE_INPUTS, DOMICILE_INPUT_SOURCE
        ):
            answer = person(alias, qualifying_year)
            allows_us_domicile = where(rows, answer, allows_us_domicile)
            answered_no = rows & ~answer
        # A no counts for a nonimmigrant whose qualifying-year status is unknown.
        nonimmigrant = _eligible_status(
            person, period, ["NONIMMIGRANT"], False, status == "NONIMMIGRANT"
        )
        resident_in_qualifying_year = _alaska_residence(person, qualifying_year, True)
        status_in_qualifying_year = _eligible_status(
            person,
            qualifying_year,
            statuses,
            allows_us_domicile,
            ~(nonimmigrant & answered_no),
        )

        # Age alone may place an infant in either calendar year.
        birth_year = (
            person("birth_year", period)
            if has_input_for_period(simulation, "birth_year", period)
            else 0
        )
        born_in_time = birth_year <= qualifying_year.start.year
        born_in_qualifying_year = birth_year == qualifying_year.start.year
        needs_eligible_parent = born_in_qualifying_year & has_parent_ids(person, period)

        eligible_base = (
            resident & current_status & resident_in_qualifying_year & born_in_time
        )
        ordinary = eligible_base & status_in_qualifying_year
        adopted = np.zeros(person.count, dtype=bool)
        # 15 AAC 23.154(f) has no two-year limit. Look back through
        # childhood, including the dividend year and 18 preceding years.
        for offset in range(19):
            year = period.offset(-offset)
            if has_input_for_period(simulation, "adopted_this_year", year):
                adopted |= person("adopted_this_year", year)
        # Adoption waives only the timing test, not the current status test.
        return _with_eligible_parent(
            person,
            period,
            ordinary & ~needs_eligible_parent,
            (ordinary & needs_eligible_parent) | (eligible_base & adopted),
            ordinary & needs_eligible_parent,
        )
