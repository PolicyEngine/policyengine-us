from policyengine_us.model_api import *


class MedicaidCostGroup(Enum):
    LTSS = "Institutional long-term services and supports"
    MEDICARE_DUAL_NON_LTSS = "Non-LTSS Medicare dual"
    DISABLED_NON_MEDICARE = "Non-Medicare disabled"
    CHILD = "Child"
    ADULT_PARENT_OR_PREGNANT = "Parent or pregnant adult"
    ADULT_OTHER = "Other non-disabled adult"


class medicaid_cost_group(Variable):
    value_type = Enum
    possible_values = MedicaidCostGroup
    default_value = MedicaidCostGroup.ADULT_OTHER
    entity = Person
    label = "Medicaid policy-invariant cost group"
    definition_period = YEAR
    documentation = (
        "Policy-invariant cost/risk group used to value Medicaid benefits "
        "independently of a person's legal Medicaid eligibility pathway "
        "(medicaid_category). Precedence order: "
        "(1) LTSS for residents of Medicaid nursing facilities or ICF/IIDs "
        "(receives_medicaid_long_term_care_services or any month of "
        "is_in_medicaid_facility); "
        "(2) MEDICARE_DUAL_NON_LTSS for community Medicare-eligible "
        "beneficiaries (where Medicare is primary payer under "
        "42 U.S.C. 1396a(a)(25)); "
        "(3) DISABLED_NON_MEDICARE for non-Medicare disabled or blind "
        "individuals (is_disabled, is_blind, or "
        "meets_ssi_disability_criteria — evaluated before the SSI SGA screen "
        "so SSI policy reforms never reclassify cost groups); "
        "(4) CHILD for individuals under age 19; "
        "(5) ADULT_PARENT_OR_PREGNANT for pregnant adults, parents "
        "(is_parent), or tax-unit heads/spouses with a minor dependent "
        "under age 19; "
        "(6) ADULT_OTHER for all other non-disabled, non-Medicare adults."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#a_25",
        # PDF pages 64-65, 69-71
        "https://www.macpac.gov/wp-content/uploads/2026/02/MACSTATS_Feb2026_WEB_508.pdf#page=64",
        # PDF pages 38, 43-44, 64
        "https://www.macpac.gov/wp-content/uploads/2026/10/Dec25_MedPAC_MACPAC_DualsDataBook-WEB508-FINAL.pdf#page=38",
    )

    def formula(person, period, parameters):
        in_facility_any_month = np.zeros(person.count, dtype=bool)
        for month in period.get_subperiods(MONTH):
            in_facility_any_month |= person("is_in_medicaid_facility", month)
        is_ltss = (
            person("receives_medicaid_long_term_care_services", period)
            | in_facility_any_month
        )

        is_medicare = person("is_medicare_eligible", period)

        is_disabled_trait = (
            person("is_disabled", period)
            | person("is_blind", period)
            | person("meets_ssi_disability_criteria", period)
        )

        age = person("age", period)
        is_child = age < 19

        is_minor_dependent = is_child & person("is_tax_unit_dependent", period)
        is_tax_unit_caretaker = (
            person("is_tax_unit_head_or_spouse", period)
            & ~person("is_tax_unit_dependent", period)
            & (person.tax_unit.sum(is_minor_dependent) > 0)
        )
        is_parent_or_pregnant = (
            person("is_pregnant", period)
            | person("is_parent", period)
            | is_tax_unit_caretaker
        )

        return select(
            [
                is_ltss,
                is_medicare,
                is_disabled_trait,
                is_child,
                is_parent_or_pregnant,
            ],
            [
                MedicaidCostGroup.LTSS,
                MedicaidCostGroup.MEDICARE_DUAL_NON_LTSS,
                MedicaidCostGroup.DISABLED_NON_MEDICARE,
                MedicaidCostGroup.CHILD,
                MedicaidCostGroup.ADULT_PARENT_OR_PREGNANT,
            ],
            default=MedicaidCostGroup.ADULT_OTHER,
        )
