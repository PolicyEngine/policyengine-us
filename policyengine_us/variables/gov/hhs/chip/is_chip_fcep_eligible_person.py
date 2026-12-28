from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
    medicaid_income_eligible,
)


class is_chip_fcep_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Pregnant person eligible for CHIP through the FCEP option"
    documentation = (
        "Determines whether a pregnant person is eligible for the Children's "
        "Health Insurance Program through the From-Conception-to-End-of-"
        "Pregnancy option. This is modeled as a pregnant-person proxy because "
        "PolicyEngine-US does not represent unborn-child entities."
    )
    definition_period = YEAR
    reference = (
        # CMS: the FCEP option covers the unborn child from conception to end of
        # pregnancy "regardless of their parent's citizenship or immigration status."
        "https://www.medicaid.gov/chip/chip-eligibility-enrollment",
        # 42 CFR 457.10 defines "child" to include the period from conception to
        # birth, so the unborn child (not the parent) is the CHIP beneficiary.
        "https://www.ecfr.gov/current/title-42/section-457.10",
        "https://www.ecfr.gov/current/title-42/section-457.310#p-457.310(b)(2)",
        "https://www.kff.org/affordable-care-act/state-indicator/medicaid-and-chip-income-eligibility-limits-for-pregnant-women-as-a-percent-of-the-federal-poverty-level",
        # California's FCEP population is the Medi-Cal Access Program. WIC
        # § 15833 excludes applicants eligible for no-cost Medi-Cal or Medicare
        # and WIC § 15834 excludes services already covered by private coverage.
        # 10 CCR § 2699.200 is the former MRMIB Access for Infants and Mothers
        # (AIM) regulation; its 200-300 percent FPL band and $50 prepayment are
        # superseded by WIC § 15832. Only (b)(1)(F)-(G) (no-cost Medi-Cal or
        # Medicare; private maternity coverage and the maternity-only deductible
        # or copayment above $500 exception) are relied on here.
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=15833.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=15834.",
        "https://www.law.cornell.edu/regulations/california/10-CCR-2699.200",
        # Texas CHIP perinatal household: 1 Tex. Admin. Code 370.807(h) and
        # Texas Works Handbook D-321.
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-370-807",
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/d-320-budget-group",
    )

    def formula(person, period, parameters):
        # Get state code
        state_code = person.household("state_code", period)

        # Check pregnancy status
        is_pregnant = person("is_pregnant", period)

        # Check if state offers the FCEP option
        p = parameters(period).gov.hhs.chip.fcep
        income_limit = p.income_limit[state_code]

        state_has_fcep = income_limit > 0

        # Alabama phased in its FCEP coverage ("ALL Babies") by county before
        # extending it statewide, so it is the only state whose FCEP coverage is
        # geographically limited. Every other state that offers FCEP covers its
        # whole territory, so the county gate only applies within Alabama.
        in_alabama = state_code == StateCode.AL
        alabama_statewide = p.al_statewide
        county = person.household("county_str", period)
        in_alabama_fcep_county = np.isin(county, p.al_counties)
        # Households with an UNKNOWN county still qualify once coverage is
        # statewide; before then they must fall in a covered county.
        alabama_geographic_eligible = alabama_statewide | in_alabama_fcep_county
        fcep_geographic_eligible = ~in_alabama | alabama_geographic_eligible

        # The parent's immigration status is not tested: under the FCEP option the
        # unborn child is the CHIP beneficiary, and CMS provides prenatal and
        # pregnancy-related benefits regardless of the parent's citizenship or
        # immigration status (42 CFR 457.10).

        # Check income eligibility
        # CHIP is for pregnant women who make too much for Medicaid but below CHIP limits
        # First, check if not eligible for Medicaid
        medicaid_eligible = person("is_medicaid_eligible", period)

        # Check if family income is below CHIP threshold
        income_eligible = medicaid_income_eligible(
            person, period, parameters, income_limit, chip=True
        )
        tx = parameters(period).gov.states.tx.hhs.chip.perinatal.household
        if tx.counts_other_members_expected_children:
            # 1 Tex. Admin. Code 370.807(h) and Texas Works Handbook D-321
            # count the expected children of every pregnant member in a CHIP
            # perinatal applicant's household. Texas Medicaid counts them the
            # same way from the same date (1 Tex. Admin. Code 366.1107(h)), so
            # the Medicaid household gives the perinatal size. Plan page CS15
            # counts another pregnant member as just herself, and the other
            # Texas CHIP tests keep that count.
            # Candidate: us-tx:chip-perinatal-pregnant-member-family-size
            # until registered.
            texas_perinatal_eligible = medicaid_income_eligible(
                person, period, parameters, income_limit
            )
            income_eligible = where(
                state_code == StateCode.TX, texas_perinatal_eligible, income_eligible
            )

        # The unborn child is a targeted low-income child, so it must not be
        # covered under a group health plan or health insurance coverage
        # (42 CFR 457.310(b)(2)). The pregnant person's coverage stands in for
        # the unborn child's. California's FCEP population above the Medi-Cal
        # pregnancy limit is the Medi-Cal Access Program (MCAP), which states
        # the same exclusions (WIC §§ 15833-15834; former AIM rule 10 CCR
        # § 2699.200(b)(1)(F)-(G)). MCAP's exception for private plans that
        # omit maternity benefits, or carry a maternity-only deductible or
        # copayment above $500, is not modeled.
        has_disqualifying_coverage = person(
            "has_chip_disqualifying_health_coverage", period
        )

        return (
            is_pregnant
            & state_has_fcep
            & fcep_geographic_eligible
            & ~medicaid_eligible
            & income_eligible
            & ~has_disqualifying_coverage
        )
