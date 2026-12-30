from policyengine_us.model_api import *


class ny_medicaid_family_medically_needy_full_coverage(Variable):
    value_type = bool
    entity = Person
    label = "New York medically needy family coverage including inpatient care"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.8",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=202",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/excess_income.htm",
    )

    def formula(person, period, parameters):
        category = person("ny_medicaid_excess_income_category", period)
        if not category.any():
            return False
        p = parameters(period).gov.states.ny.hhs.medicaid.medically_needy
        direct = person("ny_medicaid_family_medically_needy_spend_down", period) <= 0
        period_met = np.zeros(person.count, dtype=bool)
        for offset in range(p.full_coverage_months):
            month = period.offset(-offset, "month")
            period_met = period_met | person(
                "ny_medicaid_excess_income_six_month_test", month
            )
        return category & (direct | period_met)
