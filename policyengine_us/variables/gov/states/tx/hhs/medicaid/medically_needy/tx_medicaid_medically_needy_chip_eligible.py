from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
    medicaid_income_eligible,
)


class tx_medicaid_medically_needy_chip_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Texas CHIP eligibility before family Medicaid spenddown"
    definition_period = YEAR
    defined_for = StateCode.TX
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1350-calculating-household-income",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-370-807",
    )

    def formula(person, period, parameters):
        # A-1359.1 screens CHIP first. Final CHIP eligibility itself reads
        # Medicaid, so leave out the enrollment this test helps determine.
        hhs = parameters(period).gov.hhs
        chip = hhs.chip
        disqualifying = [
            source
            for source in chip.disqualifying_health_coverage
            if source != "medicaid_enrolled"
        ]
        insured = add(person, period, disqualifying) > 0
        state = person.household("state_code", period)
        child = (
            (person("age", period) < chip.child.max_age)
            & person("is_chip_immigration_status_eligible", period)
            & medicaid_income_eligible(
                person, period, parameters, chip.child.income_limit[state], chip=True
            )
        )
        # Texas perinatal CHIP uses the Medicaid size when the state's
        # election counts other household members' expected children.
        tx = parameters(period).gov.states.tx.hhs.chip.perinatal.household
        perinatal = person("is_pregnant", period) & medicaid_income_eligible(
            person,
            period,
            parameters,
            chip.fcep.income_limit[state],
            chip=not tx.counts_other_members_expected_children,
        )
        return (child | perinatal) & ~insured
