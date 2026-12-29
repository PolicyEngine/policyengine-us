from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_household_income_monthly import (
    current_medicaid_household_income,
)
from policyengine_us.variables.gov.states.tx.hhs.medicaid.medically_needy._family_budget import (
    tx_monthly_guideline,
)


class tx_medicaid_medically_needy_chip_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Texas CHIP eligibility before family Medicaid spenddown"
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/c-130-medical-programs",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1340-income-limits",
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
        year = period.this_year
        insured = add(person, year, disqualifying) > 0
        state = person.household("state_code", year)
        tx = parameters(period).gov.states.tx.hhs
        disregard = tx.medicaid.parent.income_limit.fpl_disregard
        income = current_medicaid_household_income(person, period)

        def within_limit(rate, size):
            # TA 84 and TA 85 use the chart in effect for the budget month.
            # The national percentages already include the five-point disregard.
            standard, deduction = tx_monthly_guideline(
                person, period, parameters, size, np.round(rate - disregard, 6)
            )
            return np.round(income, 2) <= np.round(standard + deduction, 2)

        chip_size = person("chip_household_size", year)
        child = (
            (person("age_in_month", period) < chip.child.max_age)
            & person("is_chip_immigration_status_eligible", year)
            & within_limit(chip.child.income_limit[state], chip_size)
        )
        household = tx.chip.perinatal.household
        size = (
            person("medicaid_household_size", year)
            if household.counts_other_members_expected_children
            else chip_size
        )
        perinatal = person("is_pregnant", year) & within_limit(
            chip.fcep.income_limit[state], size
        )
        return (child | perinatal) & ~insured
