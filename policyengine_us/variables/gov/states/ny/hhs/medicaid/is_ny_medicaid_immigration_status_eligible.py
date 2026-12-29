from policyengine_us.model_api import *


class is_ny_medicaid_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for New York state-funded Medicaid by immigration status"
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/SOS/366",
        "https://www.health.ny.gov/health_care/medicaid/publications/docs/gis/16ma004.htm",
        "https://www.health.ny.gov/health_care/medicaid/publications/gis/18ma005.htm",
        "https://www.cms.gov/files/document/ny-1332-waiver_updated-application12182023.pdf#page=24",
        "https://info.nystateofhealth.ny.gov/sites/default/files/June%20Webinar%20-%20NY%20State%20of%20Health%20Changes%20for%202026.pdf#page=15",
    )
    documentation = """
    New York gives state-funded Medicaid to residents it treats as
    permanently residing under color of law, Deferred Action for Childhood
    Arrivals recipients among them. Seniors aged 65 or older with Temporary
    Protected Status or lawful permanent residence pass the state-funded
    test when they fail the federal immigration test. From 2024 so do
    seniors with a pending asylum application or a valid nonimmigrant
    status. The Essential Plan was due to take DACA recipients aged 19 to 64
    with income up to 250% of the poverty level from August 1, 2024. New
    York returned Essential Plan 3 and 4 recipients to Medicaid on July 1,
    2026. This annual test reads the schedule on January 1, so only 2025 and
    2026 exclude ages 19 to 64. In those years,
    ny_non_magi_daca_medicaid_eligible covers adults in blind or disabled
    groups above the plan limit by both Medicaid and tax-family income, or
    eligible for Medicare or enrolled in employer coverage.
    From 2027 all DACA recipients pass this test. Medicaid income limits
    and other eligibility requirements still apply.
    """
    defined_for = StateCode.NY

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.hhs.medicaid
        immigration_status = person("immigration_status", period)
        immigration_status_str = immigration_status.decode_to_str()
        state_funded_status = np.isin(
            immigration_status_str,
            p.state_funded_immigration_statuses,
        )
        # NY Social Services Law § 366(1)(g)(4)(a) uses the same age-65
        # threshold as the Medicaid aged group. Aliessa and GIS 16 MA/004
        # establish the route for permanent residents and TPS holders before
        # that provision.
        aged = person("is_ssi_aged", period)
        state_funded_senior_status = np.isin(
            immigration_status_str, p.state_funded_senior_immigration_statuses
        )
        federally_eligible = person(
            "is_federal_medicaid_immigration_status_eligible", period
        )
        senior_eligible = aged & state_funded_senior_status & ~federally_eligible

        # The Essential Plan was due to take DACA recipients aged 19 to 64
        # with income up to 250% of the poverty level. The test reads age
        # alone. It cannot read Essential Plan eligibility, which itself
        # reads Medicaid, or medicaid_income_level, which reaches this test
        # through tax filing status and other programs.
        # Check non-MAGI coverage separately in ny_non_magi_daca_medicaid_eligible.
        daca = immigration_status == immigration_status.possible_values.DACA
        age = person("age", period)
        in_essential_plan_ages = p.daca_in_essential_plan.calc(age).astype(bool)
        return senior_eligible | (
            state_funded_status & ~(daca & in_essential_plan_ages)
        )
