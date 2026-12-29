from policyengine_us.model_api import *


class ny_non_magi_daca_medicaid_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for New York state-funded non-MAGI Medicaid as a DACA recipient"
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/SOS/366",
        # PDF pages 24-25
        "https://www.cms.gov/files/document/ny-1332-waiver_updated-application12182023.pdf#page=24",
    )
    documentation = """
    New York Social Services Law § 366(1)(g) directs only MAGI-eligible
    DACA recipients to the Essential Plan. Blind or disabled adults may
    qualify for state-funded Medicaid under § 366(1)(c)(2). For these
    adults, checking the Essential Plan first follows New York’s waiver
    application (pages 24–25), which proposes moving all income-eligible
    DACA applicants who meet the plan’s other criteria.
    """

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.hhs.medicaid
        bhp = parameters(period).gov.hhs.basic_health_program.eligibility
        status = person("immigration_status", period)
        age = person("age", period)
        left_out = (status == status.possible_values.DACA) & (
            p.daca_in_essential_plan.calc(age).astype(bool)
        )
        category = person("medicaid_category", period)
        non_magi = np.isin(category.decode_to_str(), p.non_magi_categories)

        # Both full BHP and CHIP eligibility depend on Medicaid eligibility.
        # Check only the independent plan conditions for these adults.
        limit = where(
            "NY" in bhp.expanded_income_limit_states,
            bhp.expanded_income_limit,
            bhp.income_limit,
        )
        plan_can_take = (
            person("is_basic_health_program_immigration_status_eligible", period)
            & (person("medicaid_income_level", period) <= limit)
            & ~person("is_medicare_eligible", period)
            & ~person("is_aca_eshi_eligible", period)
        )
        return left_out & non_magi & ~plan_can_take
