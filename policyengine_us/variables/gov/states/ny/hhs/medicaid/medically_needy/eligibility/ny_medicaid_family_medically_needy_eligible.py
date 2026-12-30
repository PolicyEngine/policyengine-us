from policyengine_us.model_api import *


class ny_medicaid_family_medically_needy_eligible(Variable):
    value_type = bool
    entity = Person
    label = "New York family meets the initial medically needy outpatient test"
    documentation = (
        "Monthly financial qualification before enrollment and continuation. "
        "Apply pregnancy protection when counting enrolled months, after "
        "giving priority to other coverage. A new monthly financial test "
        "does not terminate an existing pregnancy enrollment."
    )
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.170",
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.8",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/excess_income.htm",
        "https://healthweb-back.health.ny.gov/health_care/medicaid/publications/docs/gis/26ma05_att1.pdf#page=2",
    )

    def formula(person, period, parameters):
        group = person("ny_medicaid_excess_income_category", period)
        if not group.any():
            return False
        outpatient = person("ny_medicaid_excess_income_monthly_test", period)
        full = person("ny_medicaid_family_medically_needy_full_coverage", period)
        return group & (outpatient | full)
