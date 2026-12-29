from policyengine_us.model_api import *


class is_emergency_medicaid_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Emergency Medicaid"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396b/#v-2",
        "https://www.law.cornell.edu/cfr/text/42/435.139",
        "https://www.law.cornell.edu/cfr/text/42/435.406",
        # 42 USC 1396a(xx), added by section 71119.
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/html/PLAW-119publ21.htm",
        # Chapter 27 of 2026 (SB 164), enacted budget.
        "https://lao.ca.gov/Publications/Report/5210",
        # January proposal and restricted-scope Medi-Cal.
        "https://lao.ca.gov/Publications/Report/5146",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.emergency_medicaid

        has_emergency_condition = person("has_emergency_medical_condition", period)
        medicaid_category = person("medicaid_category", period)
        meets_medicaid_requirements = (
            medicaid_category != medicaid_category.possible_values.NONE
        )
        immigration_status_eligible = person(
            "is_medicaid_immigration_status_eligible", period
        )

        # Under 42 CFR 435.139, states must cover emergency care for
        # noncitizens who meet the other eligibility rules. Those who lose
        # state-funded coverage under the work requirement can still qualify.
        work_denial = False
        if parameters(period).gov.hhs.medicaid.eligibility.work_requirements.applies:
            work_denial = ~person(
                "is_federal_medicaid_immigration_status_eligible", period
            ) & person("is_medicaid_ineligible_due_to_work_requirement", period)

        return (
            p.enabled
            & has_emergency_condition
            & meets_medicaid_requirements
            & (~immigration_status_eligible | work_denial)
            & ~person("ny_non_magi_daca_medicaid_eligible", period)
        )
