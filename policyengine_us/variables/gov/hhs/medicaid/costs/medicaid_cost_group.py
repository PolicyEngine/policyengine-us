from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class MedicaidCostGroup(Enum):
    LTSS = "Institutional long-term services and supports"
    HCBS_LTSS = "Home and community-based long-term services and supports"
    AGED = "Aged (65 and older, non-LTSS)"
    DISABLED = "Disabled (under 65, non-LTSS)"
    CHILD = "Child (under 19, non-disabled, non-LTSS)"
    ADULT_PARENT_OR_PREGNANT = "Parent or pregnant adult (19 to 64)"
    ADULT_OTHER = "Other non-disabled adult (19 to 64)"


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
        "(1) LTSS for residents of Medicaid nursing facilities or ICF/IIDs "
        "(any month of is_in_medicaid_facility or medicaid_ltss_setting == "
        "INSTITUTIONAL, or receives_medicaid_long_term_care_services without "
        "an HCBS setting); "
        "(2) HCBS_LTSS for non-institutional home- and community-based LTSS "
        "enrollees (any month of medicaid_ltss_setting == HCBS without "
        "institutional LTSS); "
        "(3) AGED for individuals age 65 and older (non-LTSS); "
        "(4) DISABLED for disabled or blind individuals under age 65 "
        "(is_disabled, is_blind, or meets_ssi_disability_criteria, evaluated "
        "before the SSI SGA screen); "
        "(5) CHILD for non-disabled individuals under age 19; "
        "(6) ADULT_PARENT_OR_PREGNANT for pregnant adults, parents "
        "(is_parent), or demographic adult caretakers of a minor under age 19 "
        "in their tax unit who has no co-resident linked parent (computed "
        "strictly from demographic inputs without IRS dependent-age rules or "
        "inferred marital units); "
        "(7) ADULT_OTHER for all other non-disabled adults ages 19 to 64. "
        "Statutory Medicare secondary-payer wraparound (42 U.S.C. "
        "1396a(a)(25)) is applied separately in medicaid_cost_if_enrolled "
        "based on medicare_enrolled for non-LTSS enrollees."
    )
    reference = (
        # PDF pages 64-65, 69-71
        "https://www.macpac.gov/wp-content/uploads/2026/02/MACSTATS_Feb2026_WEB_508.pdf#page=64",
        # PDF pages 38-39, 43-44, 63-64
        "https://www.macpac.gov/wp-content/uploads/2026/10/Dec25_MedPAC_MACPAC_DualsDataBook-WEB508-FINAL.pdf#page=38",
    )

    def formula(person, period, parameters):
        in_facility_any_month = np.zeros(person.count, dtype=bool)
        institutional_setting_any_month = np.zeros(person.count, dtype=bool)
        hcbs_setting_any_month = np.zeros(person.count, dtype=bool)
        for month in period.get_subperiods(MONTH):
            in_facility_any_month |= person("is_in_medicaid_facility", month)
            setting = person("medicaid_ltss_setting", month)
            settings = setting.possible_values
            institutional_setting_any_month |= setting == settings.INSTITUTIONAL
            hcbs_setting_any_month |= setting == settings.HCBS

        receives_ltc = person("receives_medicaid_long_term_care_services", period)
        # Institutional LTSS takes precedence when a person has both
        # institutional and HCBS utilization in the year (MACStats Exhibit 20).
        is_institutional_ltss = (
            in_facility_any_month
            | institutional_setting_any_month
            | (receives_ltc & ~hcbs_setting_any_month)
        )
        is_hcbs_ltss = ~is_institutional_ltss & hcbs_setting_any_month

        age = person("age", period)
        is_aged = age >= 65
        is_disabled_trait = ~is_aged & (
            person("is_disabled", period)
            | person("is_blind", period)
            | person("meets_ssi_disability_criteria", period)
        )
        is_minor = age < 19

        # Pure demographic caretaker identification: reads zero tax or benefit
        # policy parameters and avoids inferred marital units / IRS role
        # formulas whose dependent age limits can be reformed.
        tax_unit = person.tax_unit
        role = person("tax_unit_role_input", period)
        roles = role.possible_values
        roles_supplied = tax_unit("tax_unit_roles_supplied", period)
        supplied_caretaker = (role == roles.HEAD) | (role == roles.SPOUSE)

        home_p1, home_p2 = co_resident_parent_indices(person, period)
        is_linked_child = (home_p1 >= 0) | (home_p2 >= 0)

        # Only minors with a co-resident linked parent are excluded from
        # tax-unit caretaker inference; a nonresident parent ID must not erase
        # a resident caretaker (e.g., an aunt or grandparent claiming the child).
        has_any_minor = tax_unit.any(is_minor)
        has_unlinked_minor = tax_unit.any(is_minor & ~is_linked_child)
        has_minor_for_caretaker = where(
            roles_supplied, has_any_minor, has_unlinked_minor
        )

        adult_candidate = ~is_minor & ~is_linked_child
        has_unlinked_adult = tax_unit.any(adult_candidate)
        adult_candidate = where(has_unlinked_adult, adult_candidate, ~is_minor)

        caretaker_1 = person.get_rank(tax_unit, -age, adult_candidate) == 0
        caretaker_1_age = tax_unit.max(where(caretaker_1, age, 0))
        is_young_student = (
            (age < 24)
            & person("is_full_time_student", period)
            & (age < caretaker_1_age)
        )
        caretaker_2_candidate = adult_candidate & ~caretaker_1 & ~is_young_student
        caretaker_2 = person.get_rank(tax_unit, -age, caretaker_2_candidate) == 0
        inferred_caretaker = caretaker_1 | caretaker_2

        is_tax_unit_caretaker = (
            ~is_minor
            & has_minor_for_caretaker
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
