from policyengine_us.model_api import *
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


class MedicaidCostGroup(Enum):
    LTSS = "Institutional long-term services and supports"
    HCBS_LTSS = "Home and community-based long-term services and supports"
    AGED = "Aged (65 and older, non-LTSS)"
    DISABLED = "Disabled (under 65, non-LTSS)"
    CHILD = "Child (under 19, not in the disabled group, non-LTSS)"
    ADULT_PARENT_OR_PREGNANT = "Parent or pregnant adult (19 to 64)"
    ADULT_OTHER = "Other adult (19 to 64)"


class medicaid_cost_group(Variable):
    value_type = Enum
    possible_values = MedicaidCostGroup
    default_value = MedicaidCostGroup.ADULT_OTHER
    entity = Person
    label = "Medicaid policy-invariant cost group"
    definition_period = YEAR
    documentation = (
        "Strictly policy-invariant demographic and health-risk group used to "
        "value Medicaid benefits independently of legal eligibility pathways "
        "(medicaid_category) and tax/benefit policy parameters. Reads zero "
        "policy parameters anywhere in its dependency graph. Precedence order "
        "(aligned with MACPAC Exhibits 20 and 22): "
        "(1) LTSS for actual institutional LTSS users (any month of "
        "is_in_medicaid_facility, or receives_medicaid_long_term_care_services "
        "without any HCBS setting); "
        "(2) HCBS_LTSS for actual non-institutional HCBS LTSS users "
        "(receives_medicaid_long_term_care_services with any month of "
        "medicaid_ltss_setting == HCBS and no Medicaid facility stay; "
        "medicaid_ltss_setting alone selects a financial screen and "
        "never overrides non-receipt or facility status); "
        "(3) AGED for individuals age 65 and older (non-LTSS); "
        "(4) DISABLED for individuals under age 65 with a program disability: "
        "meets_ssi_disability_criteria (evaluated before the SSI SGA screen), "
        "is_blind, reported SSI in any month (receives_ssi, or an amount "
        "supplied as an input for ssi), or "
        "reported Social Security disability benefits above zero "
        "(social_security_disability_reported, or an amount supplied as an "
        "input for social_security_disability). Under 65, SSI requires "
        "blindness or disability (42 U.S.C. 1382c(a)(1)). MACPAC Exhibit 22 "
        "defines this category as children and adults under 65 'who qualify "
        "for Medicaid on the basis of disability'. is_disabled is left out "
        "because the microdata sets it for a yes to any of six survey "
        "difficulty questions (or for reported SSI, which counts here when "
        "supplied under either name). is_blind means statutory blindness in the SSI rules, "
        "but the microdata fills it from the survey question about serious "
        "difficulty seeing. The calculated ssi and "
        "social_security_disability are never read, because benefit reforms "
        "change them; "
        "(5) CHILD for all other individuals under age 19; "
        "(6) ADULT_PARENT_OR_PREGNANT for pregnant adults, parents "
        "(is_parent), or co-resident demographic adult caretakers of a minor "
        "under age 19 in the same tax unit and household who has no "
        "co-resident linked parent (computed strictly from demographic and "
        "supplied-role inputs without IRS dependent-age rules or inferred "
        "marital units); "
        "(7) ADULT_OTHER for all other adults ages 19 to 64. "
        "Secondary-payer adjustments grounded in federal third-party liability "
        "rules (42 U.S.C. 1396a(a)(25), 42 CFR 433.139) are applied "
        "separately in medicaid_cost_if_enrolled for non-LTSS enrollees "
        "based on medicare_enrolled (Medicare dual wraparound) and has_esi "
        "(modeled employer-sponsored insurance TPL multiplier)."
    )
    reference = (
        # PDF pages 64-65, 69-71 (page 70 defines the disabled category)
        "https://www.macpac.gov/wp-content/uploads/2026/02/MACSTATS_Feb2026_WEB_508.pdf#page=64",
        # PDF pages 38-39, 43-44, 63-64
        "https://www.macpac.gov/wp-content/uploads/2026/10/Dec25_MedPAC_MACPAC_DualsDataBook-WEB508-FINAL.pdf#page=38",
    )

    def formula(person, period, parameters):
        in_facility_any_month = np.zeros(person.count, dtype=bool)
        hcbs_setting_any_month = np.zeros(person.count, dtype=bool)
        reports_ssi_any_month = np.zeros(person.count, dtype=bool)
        for month in period.get_subperiods(MONTH):
            in_facility_any_month |= person("is_in_medicaid_facility", month)
            reports_ssi_any_month |= _reports_ssi(person, month)
            setting = person("medicaid_ltss_setting", month)
            hcbs_setting_any_month |= setting == setting.possible_values.HCBS

        # medicaid_ltss_setting alone selects an LTSS financial screen and does
        # not establish service receipt or institutional residency. Require
        # either an actual facility stay (LTSS) or explicit annual receipt
        # (receives_medicaid_long_term_care_services): when receiving LTSS
        # without any Medicaid facility stay, an HCBS setting routes to
        # HCBS_LTSS even if an institutional financial screen also appears in
        # another month.
        receives_ltc = person("receives_medicaid_long_term_care_services", period)
        is_institutional_ltss = in_facility_any_month | (
            receives_ltc & ~hcbs_setting_any_month
        )
        is_hcbs_ltss = ~in_facility_any_month & receives_ltc & hcbs_setting_any_month

        age = person("age", period)
        is_aged = age >= 65
        is_disabled_trait = ~is_aged & (
            person("meets_ssi_disability_criteria", period)
            | person("is_blind", period)
            | reports_ssi_any_month
            | _receives_disability_benefits(person, period)
        )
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
                is_institutional_ltss,
                is_hcbs_ltss,
                is_aged,
                is_disabled_trait,
                is_minor,
                is_parent_or_pregnant,
            ],
            [
                MedicaidCostGroup.LTSS,
                MedicaidCostGroup.HCBS_LTSS,
                MedicaidCostGroup.AGED,
                MedicaidCostGroup.DISABLED,
                MedicaidCostGroup.CHILD,
                MedicaidCostGroup.ADULT_PARENT_OR_PREGNANT,
            ],
            default=MedicaidCostGroup.ADULT_OTHER,
        )
