from policyengine_us.model_api import *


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
        "Demographic and health-risk group used to value Medicaid benefits. "
        "It reads one current-law result, the working disabled buy-in category, "
        "so a reform changing eligibility pathways leaves the group unchanged. "
        "Precedence order "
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
        "current-law eligibility through WORKING_DISABLED_BUY_IN, "
        "meets_ssi_disability_criteria (evaluated before the SSI SGA screen), "
        "is_blind, protected section 1619(b) status in any month, "
        "reported cash SSI in any month (receives_ssi, or an amount "
        "supplied as an input for ssi), or "
        "reported Social Security disability benefits above zero "
        "(social_security_disability_reported, or an amount supplied as an "
        "input for social_security_disability). Under 65, SSI requires "
        "blindness or disability (42 U.S.C. 1382c(a)(1)). MACPAC Exhibit 22 "
        "defines this category as children and adults under 65 'who qualify "
        "for Medicaid on the basis of disability'. is_disabled alone is insufficient "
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
        for month in period.get_subperiods(MONTH):
            in_facility_any_month |= person("is_in_medicaid_facility", month)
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

        non_ltss_group = person("medicaid_non_ltss_cost_group", period)
        return select(
            [is_institutional_ltss, is_hcbs_ltss],
            [MedicaidCostGroup.LTSS, MedicaidCostGroup.HCBS_LTSS],
            default=non_ltss_group.decode(),
        )
