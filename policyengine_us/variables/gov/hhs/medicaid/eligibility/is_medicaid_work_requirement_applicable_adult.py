from policyengine_us.model_api import *


class is_medicaid_work_requirement_applicable_adult(Variable):
    value_type = bool
    entity = Person
    label = "Adult subject to Medicaid work requirements"
    definition_period = YEAR
    reference = (
        "https://www.congress.gov/bill/119th-congress/house-bill/1/text",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/cib12082025.pdf",
        "https://www.ecfr.gov/current/title-42/section-435.551",
        "https://nyhealthaccess.org/entry/264/",
        "https://code.dccouncil.gov/us/dc/council/laws/26-55",
        "https://code.dccouncil.gov/us/dc/council/laws/26-189",
    )

    def formula(person, period, parameters):
        category = person("medicaid_category", period)
        adult_group = (category == category.possible_values.ADULT) | (
            category == category.possible_values.SECTION_1115_MEC_ADULT
        )
        # 42 CFR 435.551 covers federal adult groups. New York funds
        # its own coverage for people outside federal Medicaid.
        outside_federal_coverage = ~person(
            "is_federal_medicaid_immigration_status_eligible", period
        )
        ny_state_funded_only = (
            person("is_ny_medicaid_immigration_status_eligible", period)
            & outside_federal_coverage
        )

        # The District funds the Alliance without a work requirement.
        dc_alliance = (
            person.household("state_code_str", period) == "DC"
        ) & outside_federal_coverage
        if dc_alliance.any():
            # Annual eligibility uses January's rules. Preserve the existing
            # result for first applications after adult enrollment closes.
            # A renewal indicates earlier coverage, even after closure.
            pending = dc_alliance.copy()
            for month in period.get_subperiods(MONTH):
                review = person("medicaid_community_engagement_review", month)
                eligibility = parameters(month).gov.hhs.medicaid.eligibility
                if not eligibility.undocumented_immigrant.DC:
                    dc_alliance &= ~(
                        pending & (review == review.possible_values.APPLICATION)
                    )
                pending &= review == review.possible_values.NONE
                if not pending.any():
                    break
        return adult_group & ~ny_state_funded_only & ~dc_alliance
