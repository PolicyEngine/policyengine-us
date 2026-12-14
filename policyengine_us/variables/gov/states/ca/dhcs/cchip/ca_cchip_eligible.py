from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
    medicaid_income_eligible,
)


class ca_cchip_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for the California County Children's Health Initiative Program"
    definition_period = YEAR
    reference = (
        # WIC § 15853(a)(1): Title XXI immigration rules, family income at or
        # below 317 percent of the FPL before MAGI conversion, and no eligibility
        # for the optional targeted low-income children group, the Medi-Cal
        # Access Program, or no-cost Medi-Cal.
        "https://leginfo.legislature.ca.gov/faces/codes_displayText.xhtml?lawCode=WIC&division=9.&title=&part=3.3.&chapter=3.&article=",
        # WIC § 15850.1(d): a child is a person under 19 years of age.
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=15850.1.",
        # CHIP state plan: Population 1/CCHIP, age 0 up to 19, above 261 up to
        # and including 317 percent of the FPL, three counties.
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/SPA-24-0012-Approval.pdf#page=23",
        # Santa Clara County Medi-Cal Handbook, CCHIP: the child must "Not have
        # employer-sponsored coverage available".
        "https://stgenssa.sccgov.org/debs/program_handbooks/medi-cal/assets/35StCtyAdminHealthIns/CCHIP.htm",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho-12-002.pdf#page=1",
    )
    defined_for = StateCode.CA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ca.dhcs.cchip
        county = person.household("county_str", period)
        in_cchip_county = np.isin(county, p.counties)
        # WIC § 15850.1(d) and the state plan cover children "from age 0 up to
        # age 19", the federal CHIP definition of a child.
        age = person("age", period)
        age_eligible = age < parameters(period).gov.hhs.chip.child.max_age
        # WIC § 15853(a)(1) applies Title XXI immigration rules. California
        # elected the CHIPRA section 214 lawfully residing option for children
        # (state plan section 4.1-LR), which CMS SHO #12-002 closes to DACA
        # recipients and SHO #26-001 leaves intact after October 2026.
        immigration_eligible = person("is_chip_immigration_status_eligible", period)
        # WIC § 15853(a)(1)(A)-(B): the child must not qualify for the optional
        # targeted low-income children group or no-cost Medi-Cal. The Medi-Cal
        # exclusion is a complete floor: WIC § 14007.8 state-funded Medi-Cal
        # (is_ca_medicaid_immigration_status_eligible) covers children under 19
        # regardless of immigration status, and CCHIP shares Medi-Cal's age and
        # residency rules, so every CCHIP-county child at or below the 266 percent
        # FPL Medi-Cal child limit is Medi-Cal-eligible and no explicit lower-bound
        # parameter is needed.
        medicaid_eligible = person("is_medicaid_eligible", period)
        # WIC § 15853(a)(1)(A): the child "does not qualify for the optional
        # targeted low-income children group or the Access program". The
        # Medi-Cal Access Program is California's FCEP population (state plan
        # Population 3), so an MCAP-eligible pregnant child is not CCHIP-eligible.
        # MCAP's coverage exclusion (has_chip_disqualifying_health_coverage) is
        # also a CCHIP exclusion and both share the 3.22 FPL ceiling, so this
        # term restates WIC § 15853(a)(1)(A) and never removes a child who is
        # otherwise CCHIP-eligible; chip_category reads both variables (acyclic).
        mcap_eligible = person("is_chip_fcep_eligible_person", period)
        income_eligible = medicaid_income_eligible(
            person, period, parameters, p.income_limit
        )
        has_disqualifying_coverage = person(
            "has_chip_disqualifying_health_coverage", period
        )
        # The county handbook requires that the child "Not have
        # employer-sponsored coverage available", with no cost or minimum-value
        # test. Coverage is available when the child's own employer offers it,
        # or when a head or spouse in the child's tax unit is offered family
        # coverage that the child may join. A supplied (not the calculated)
        # offered_aca_disqualifying_esi also counts, since the calculated value
        # applies the federal affordability test.
        own_offer = person("offered_esi", period)
        offers_family_coverage = (
            own_offer
            & person("esi_family_coverage_offered", period)
            & person("is_tax_unit_head_or_spouse", period)
        )
        family_offer = person.tax_unit.any(offers_family_coverage) & person(
            "esi_family_coverage_eligible", period
        )
        employer_coverage_available = own_offer | family_offer
        if has_input_for_period(
            person.simulation, "offered_aca_disqualifying_esi", period
        ):
            employer_coverage_available = employer_coverage_available | person(
                "offered_aca_disqualifying_esi", period
            )
        return (
            in_cchip_county
            & age_eligible
            & immigration_eligible
            & ~medicaid_eligible
            & ~mcap_eligible
            & income_eligible
            & ~has_disqualifying_coverage
            & ~employer_coverage_available
        )
