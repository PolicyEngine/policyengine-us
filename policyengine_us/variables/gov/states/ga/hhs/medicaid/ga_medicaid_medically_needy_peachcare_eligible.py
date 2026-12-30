from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
    medicaid_income_eligible,
)


class ga_medicaid_medically_needy_peachcare_eligible(Variable):
    entity = Person
    value_type = bool
    definition_period = YEAR
    defined_for = StateCode.GA
    label = "Georgia PeachCare eligibility before family Medicaid spenddown"
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2196/",
        "https://dch.georgia.gov/peachcare-kids/eligibility-criteria",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/appendix-a2/2026-family-limits/",
    )

    def formula(person, period, parameters):
        # PAMMS 2196 requires screening for PeachCare first. Final CHIP
        # eligibility and Medicaid enrollment depend on this spenddown.
        # Test other insurance and the regular child groups independently.
        chip = parameters(period).gov.hhs.chip
        disqualifying = [
            source
            for source in chip.disqualifying_health_coverage
            if source != "medicaid_enrolled"
        ]
        insured = add(person, period, disqualifying) > 0
        regular_child = any_(
            person,
            period,
            [
                "is_infant_for_medicaid",
                "is_young_child_for_medicaid",
                "is_older_child_for_medicaid",
            ],
        )
        within_limit = medicaid_income_eligible(
            person, period, parameters, chip.child.income_limit.GA, chip=True
        )
        return (
            (person("age", period) < chip.child.max_age)
            & person("is_chip_immigration_status_eligible", period)
            & within_limit
            & ~insured
            & ~regular_child
        )
