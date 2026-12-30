from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.costs.medicaid_cost_group import (
    MedicaidCostGroup,
)
from policyengine_us.variables.gov.hhs.medicaid.costs.medicaid_slcsp_relative_cost_index import (
    _align_baseline_values,
    _baseline_person_value,
    _baseline_simulation,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)


def _supplied_input(person, variable_name, period):
    """Return the variable's array only when supplied as an input for period.

    Checks ``holder.is_derived`` so formula-computed caches (which may depend
    on IRS policy parameters) are never read and results stay strictly
    policy-invariant and independent of calculation order. Core reads a
    neutralized variable as its default, so read the input a reform neutralized
    on a branch from storage.
    """
    holder = person.simulation.get_holder(variable_name)
    branch_name = person.simulation.branch_name
    if holder.is_derived(period, branch_name):
        return None
    if holder.variable.is_neutralized:
        storing = holder._branch_storing(period, branch_name)
        if storing is None:
            return None
        return holder._get_array_from_storage(period, storing)
    return holder.get_array(period, branch_name)


def _supplied_bool_input(person, variable_name, period):
    """Return a boolean array only when supplied as an input for period."""
    arr = _supplied_input(person, variable_name, period)
    if arr is None:
        return None
    return np.asarray(arr, dtype=bool)


def _reports_ssi(person, month):
    """Whether the person's data report SSI for the month, as receipt or as an
    amount supplied for ssi. A calculated amount never counts."""
    reports = person("receives_ssi", month)
    supplied = _supplied_input(person, "ssi", month)
    if supplied is not None:
        reports = reports | (np.asarray(supplied) > 0)
    return reports


def _receives_disability_benefits(person, period):
    """Whether the person's data report Social Security disability benefits.

    Reads inputs only, so a reform that cuts or ends the benefit moves
    social_security_disability and not this. The exception is a reform passed
    to the constructor that has neutralized social_security_disability by the
    time core loads the inputs: core then never stores an amount supplied under
    that name. An amount supplied under that
    public name reaches social_security_disability_reported, unless the
    simulation also holds the reported name for the same or an earlier period:
    the reported array then stands for everyone, with 0 for people it was not
    supplied for. A public amount for the same period still counts, as an input
    of its own. When the reported name is held only for an earlier period, the
    model reads the public amount as zero, and so does this group. Core may
    carry a reported amount from an earlier year with a calibration index. An
    index above zero scales the amount and leaves it above zero.
    """
    receives = person("social_security_disability_reported", period) > 0
    supplied = _supplied_input(person, "social_security_disability", period)
    if supplied is not None:
        receives = receives | (np.asarray(supplied) > 0)
    return receives


def _current_law_buy_in(person, period):
    """Use the disability screen of the pathway selected under current law."""
    simulation = person.simulation
    baseline = _baseline_simulation(simulation)
    if baseline is None:
        category = person("medicaid_category", period)
        return category == category.possible_values.WORKING_DISABLED_BUY_IN

    category = _baseline_person_value(baseline, simulation, "medicaid_category", period)
    buy_in = category == category.possible_values.WORKING_DISABLED_BUY_IN
    aligned = _align_baseline_values(baseline, simulation, buy_in, unmatched=False)
    return False if aligned is None else aligned


class medicaid_non_ltss_cost_group(Variable):
    value_type = Enum
    possible_values = MedicaidCostGroup
    default_value = MedicaidCostGroup.ADULT_OTHER
    entity = Person
    label = "Medicaid policy-invariant cost group without long-term care"
    definition_period = YEAR
    current_law_read = True
    documentation = (
        "The group that medicaid_cost_group gives a person who receives no "
        "long-term services and supports (LTSS): AGED, DISABLED, CHILD, "
        "ADULT_PARENT_OR_PREGNANT or ADULT_OTHER, by the definitions and the "
        "precedence order in medicaid_cost_group. It never returns LTSS or "
        "HCBS_LTSS. It prices coverage that doesn't pay for LTSS. Like "
        "medicaid_cost_group, it reads one current-law result: the "
        "WORKING_DISABLED_BUY_IN category places eligible people under 65 in "
        "DISABLED even when a reform changes their eligibility pathway."
    )
    reference = (
        # PDF pages 2-3
        "https://www.health.ny.gov/health_care/medicaid/publications/docs/adm/10adm-2.pdf#page=2",
        "https://www.law.cornell.edu/uscode/text/42/1396d#v",
        # PDF pages 69-71
        "https://www.macpac.gov/wp-content/uploads/2026/02/MACSTATS_Feb2026_WEB_508.pdf#page=69",
    )

    def formula(person, period, parameters):
        reports_ssi_any_month = np.zeros(person.count, dtype=bool)
        improved = np.zeros(person.count, dtype=bool)
        for month in period.get_subperiods(MONTH):
            reports_ssi_any_month |= _reports_ssi(person, month)
            # States can certify continuing impairment after enrollment.
            # The current-law category below still has to confirm Buy-In.
            for name in (
                "ny_mbi_wpd_medically_improved",
                "medicaid_worker_buy_in_medically_improved",
            ):
                supplied = _supplied_bool_input(person, name, month)
                if supplied is not None:
                    improved = improved | supplied

        age = person("age", period)
        is_aged = age >= 65
        is_disabled_trait = ~is_aged & (
            person("meets_ssi_disability_criteria", period)
            | person("is_blind", period)
            | reports_ssi_any_month
            | _receives_disability_benefits(person, period)
        )
        # A reported SSI disability determination establishes the same trait
        # as its underlying criteria. Never read a calculated determination
        # here, since it could change with a reform or evaluation order.
        if has_input_for_period(person.simulation, "is_ssi_disabled", period):
            is_disabled_trait |= ~is_aged & person("is_ssi_disabled", period)
        # The covered category list starts in 2015. The survey flag alone
        # does not establish that Medicaid eligibility rests on disability.
        if period.start.year >= 2015:
            candidates = (
                ~is_aged
                & ~is_disabled_trait
                & (person("is_disabled", period) | improved)
            )
            if np.any(candidates):
                is_disabled_trait |= candidates & _current_law_buy_in(person, period)
        is_minor = age < 19

        # Pure demographic caretaker identification: reads zero tax or benefit
        # policy parameters and avoids inferred marital units / IRS role
        # formulas whose dependent age limits can be reformed. Scope caretaker
        # inference strictly to co-resident tax-unit members (same tax unit AND
        # same household) so a minor in another household cannot trigger
        # caretaker pricing across household boundaries.
        tax_unit = person.tax_unit
        role = person("tax_unit_role_input", period)
        roles = role.possible_values
        roles_supplied = tax_unit("tax_unit_roles_supplied", period)
        supplied_caretaker = (role == roles.HEAD) | (role == roles.SPOUSE)

        home_p1, home_p2 = co_resident_parent_indices(person, period)
        is_linked_child = (home_p1 >= 0) | (home_p2 >= 0)

        own_hh = person.household.reference_entity.members_entity_id
        own_idx = np.arange(person.count)
        tu_members = list(group_member_indices(tax_unit))

        def any_in_coresident_tax_unit(mask):
            out = np.zeros(person.count, dtype=bool)
            for member in tu_members:
                valid = member >= 0
                same_hh = valid & (own_hh[member] == own_hh)
                out |= same_hh & mask[member]
            return out

        def max_in_coresident_tax_unit(values, mask):
            out = np.zeros(person.count, dtype=values.dtype)
            for member in tu_members:
                valid = member >= 0
                same_hh = valid & (own_hh[member] == own_hh) & mask[member]
                out = where(same_hh & (values[member] > out), values[member], out)
            return out

        def oldest_in_coresident_tax_unit(candidate):
            higher_count = np.zeros(person.count, dtype=int)
            for member in tu_members:
                valid = member >= 0
                same_hh = valid & (own_hh[member] == own_hh)
                cand_m = same_hh & candidate[member]
                higher = cand_m & (
                    (age[member] > age) | ((age[member] == age) & (member < own_idx))
                )
                higher_count += higher
            return candidate & (higher_count == 0)

        # Only co-resident minors without a co-resident linked parent trigger
        # tax-unit caretaker fallback (for both supplied and inferred roles). A
        # minor linked to a co-resident parent already marks that parent via
        # is_parent, while a nonresident parent ID still allows a co-resident
        # caretaker (e.g., an aunt or grandparent claiming the child).
        has_coresident_unlinked_minor = any_in_coresident_tax_unit(
            is_minor & ~is_linked_child
        )

        # Respect explicitly supplied role booleans (never formula-computed
        # caches) so an adult supplied as a dependent cannot displace a
        # supplied head or spouse.
        input_head = _supplied_bool_input(person, "is_tax_unit_head", period)
        input_spouse = _supplied_bool_input(person, "is_tax_unit_spouse", period)
        input_dependent = _supplied_bool_input(person, "is_tax_unit_dependent", period)

        adult_candidate = ~is_minor & ~is_linked_child
        has_unlinked_adult = any_in_coresident_tax_unit(adult_candidate)
        adult_candidate = where(has_unlinked_adult, adult_candidate, ~is_minor)

        if input_dependent is not None:
            non_dep_adult = adult_candidate & ~input_dependent
            has_non_dep_adult = any_in_coresident_tax_unit(non_dep_adult)
            adult_candidate = where(has_non_dep_adult, non_dep_adult, adult_candidate)

        if input_head is not None:
            supplied_head_adult = input_head & ~is_minor
            has_supplied_head = any_in_coresident_tax_unit(supplied_head_adult)
        else:
            supplied_head_adult = np.zeros(person.count, dtype=bool)
            has_supplied_head = np.zeros(person.count, dtype=bool)

        if input_spouse is not None:
            supplied_spouse_adult = input_spouse & ~is_minor
            has_supplied_spouse = any_in_coresident_tax_unit(supplied_spouse_adult)
        else:
            supplied_spouse_adult = np.zeros(person.count, dtype=bool)
            has_supplied_spouse = np.zeros(person.count, dtype=bool)

        slot1_candidate = adult_candidate
        if input_spouse is not None:
            non_spouse_candidate = adult_candidate & ~supplied_spouse_adult
            has_non_spouse = any_in_coresident_tax_unit(non_spouse_candidate)
            slot1_candidate = where(
                has_non_spouse, non_spouse_candidate, adult_candidate
            )

        caretaker_1 = where(
            has_supplied_head,
            supplied_head_adult,
            oldest_in_coresident_tax_unit(slot1_candidate),
        )
        caretaker_1_age = max_in_coresident_tax_unit(age, caretaker_1)
        is_young_student = (
            (age < 24)
            & person("is_full_time_student", period)
            & (age < caretaker_1_age)
        )
        caretaker_2_candidate = adult_candidate & ~caretaker_1 & ~is_young_student
        inferred_caretaker_2 = oldest_in_coresident_tax_unit(caretaker_2_candidate)
        caretaker_2 = where(
            has_supplied_spouse,
            supplied_spouse_adult & ~caretaker_1,
            inferred_caretaker_2,
        )
        inferred_caretaker = caretaker_1 | caretaker_2

        is_tax_unit_caretaker = (
            ~is_minor
            & has_coresident_unlinked_minor
            & where(roles_supplied, supplied_caretaker, inferred_caretaker)
        )
        is_parent_or_pregnant = (
            person("is_pregnant", period)
            | person("is_parent", period)
            | is_tax_unit_caretaker
        )

        return select(
            [
                is_aged,
                is_disabled_trait,
                is_minor,
                is_parent_or_pregnant,
            ],
            [
                MedicaidCostGroup.AGED,
                MedicaidCostGroup.DISABLED,
                MedicaidCostGroup.CHILD,
                MedicaidCostGroup.ADULT_PARENT_OR_PREGNANT,
            ],
            default=MedicaidCostGroup.ADULT_OTHER,
        )
