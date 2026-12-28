from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.basic_health_program._income import (
    exceeds_own_floor,
    income_exceeds,
)


class is_basic_health_program_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Basic Health Program coverage"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title42-section18051&num=0&edition=prelim",
        "https://www.ecfr.gov/current/title-42/section-600.305#p-600.305(a)(2)",
        # Household income and family size: 26 CFR 1.36B-1(d) and (e)(1).
        "https://www.ecfr.gov/current/title-42/section-600.5",
        "https://www.ecfr.gov/current/title-26/section-1.36B-1",
        "https://www.medicaid.gov/basic-health-program",
        "https://mn.gov/dhs/people-we-serve/adults/health-care/health-care-programs/programs-and-services/minnesotacare.jsp",
        "https://info.nystateofhealth.ny.gov/EssentialPlan",
        "https://www.oregon.gov/oha/ohp/pages/bridge.aspx",
        "https://hbx.dc.gov/page/basic-health-plan",
        "https://www.ecfr.gov/current/title-42/section-600.305#p-600.305(a)(3)",
    )
    documentation = """
    First slice of Basic Health Program modeling.

    This models the adult public-coverage path that substitutes for Marketplace
    coverage in states with BHP-like programs. It uses one common program path
    for MinnesotaCare, New York's Essential Plan, Oregon OHP Bridge, and DC's
    Healthy DC Plan so ACA interactions can be modeled consistently.

    Child-specific and funding-mechanism nuances remain a follow-up.
    """

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.basic_health_program.eligibility

        state = person.household("state_code_str", period)
        in_effect = np.isin(state, p.active_states)

        age = person("age", period)
        age_eligible = (age >= p.min_age) & (age < p.max_age)

        medicaid_eligible = person("is_medicaid_eligible", period)
        # 42 CFR 600.305(a)(3): eligible if "not eligible to enroll in
        # minimum essential coverage (other than a standard health plan)".
        # CHIP under the unborn child option covers the unborn child, not the
        # pregnant woman, so it is left out as it is for the credit.
        chip_eligible = person("is_chip_eligible_for_own_coverage", period)
        esi_eligible = person("is_aca_eshi_eligible", period)
        medicare_eligible = person("is_medicare_eligible", period)
        healthier_oregon_eligible = person("or_healthier_oregon_eligible", period)
        immigration_eligible = person(
            "is_basic_health_program_immigration_status_eligible", period
        )
        medicaid_immigration_status_eligible = person(
            "is_medicaid_immigration_status_eligible", period
        )

        expanded_limit_state = np.isin(state, p.expanded_income_limit_states)
        income_limit = where(
            expanded_limit_state,
            p.expanded_income_limit,
            p.income_limit,
        )
        # 42 USC 18051(e)(1)(B): standard BHP covers income above 133% FPL.
        # Lawfully present immigrants at or below that floor also qualify when
        # Medicaid-ineligible by alien status.
        above_floor, above_limit = income_exceeds(
            person, period, parameters, p.income_floor, income_limit
        )
        # Minnesota has its own rules for the family and for the year of the
        # poverty line, and the model has neither. There the stored ratio decides.
        income_level = person("medicaid_income_level", period)
        own_income_rules = np.isin(state, p.own_income_rule_states)
        above_floor = where(
            own_income_rules,
            exceeds_own_floor(person, period, parameters, p.income_floor),
            above_floor,
        )
        above_limit = where(own_income_rules, income_level > income_limit, above_limit)
        standard_income_range = above_floor & ~above_limit
        alien_status_income_range = ~above_floor & ~medicaid_immigration_status_eligible
        in_income_range = standard_income_range | alien_status_income_range

        return (
            in_effect
            & age_eligible
            & immigration_eligible
            & ~medicaid_eligible
            & ~chip_eligible
            & ~esi_eligible
            & ~medicare_eligible
            & ~healthier_oregon_eligible
            & in_income_range
        )
