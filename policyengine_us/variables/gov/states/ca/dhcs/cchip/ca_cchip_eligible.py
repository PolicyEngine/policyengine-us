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
        # CHIP state plan section 4.1.7, access to or coverage under other
        # health coverage: the box is unchecked (printed page 81).
        "https://www.medicaid.gov/CHIP/Downloads/CA-24-0012.pdf#page=84",
        # Santa Clara County Medi-Cal Handbook, CCHIP: three counties, ages
        # 0 to 19, and family income between 266 and 322 percent of the FPL.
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
        # targeted low-income children group or no-cost Medi-Cal. The annual
        # model applies the WIC § 14007.8 expansion of state-funded Medi-Cal
        # for undocumented children under 19 from 2017. The expansion took
        # effect May 1, 2016. In earlier model years, these children still
        # fail the CHIP immigration test. The Medi-Cal exclusion supplies
        # the 266 percent FPL income floor for children who pass that test.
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
            person, period, parameters, p.income_limit, chip=True
        )
        # 42 CFR 457.310(b)(2)(ii) excludes a child who is "covered under a
        # group health plan or under health insurance coverage". 42 CFR
        # 457.320(a)(7) lets a state plan add a standard on "access to, or
        # coverage under, other health coverage", and California's plan adds
        # none (section 4.1.7 is unchecked). WIC § 15853(a)(1) has no employer
        # coverage condition either. So an employer offer the child has not
        # taken does not exclude the child; enrolled coverage does.
        # Candidate: us-ca:cchip-employer-coverage-available
        has_disqualifying_coverage = person(
            "has_chip_disqualifying_health_coverage", period
        )
        return (
            in_cchip_county
            & age_eligible
            & immigration_eligible
            & ~medicaid_eligible
            & ~mcap_eligible
            & income_eligible
            & ~has_disqualifying_coverage
        )
