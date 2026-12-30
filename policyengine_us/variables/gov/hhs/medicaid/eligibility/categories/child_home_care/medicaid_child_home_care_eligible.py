from policyengine_us.model_api import *


class medicaid_child_home_care_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Medicaid at home under child institutional rules"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.225",
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_3",
    )
    documentation = "Eligible in at least one month through a current screen, reported approval or monthly agency decision. The general Medicaid enrollment rules apply separately."

    def formula_2026(person, period, parameters):
        reviewed = person("medicaid_child_home_care_state_review_met", period)
        months = period.get_subperiods(MONTH)
        if (
            not reviewed.any()
            and not any(
                has_input_for_period(
                    person.simulation, "medicaid_child_home_care_effective_month", year
                )
                for year in (period, period.last_year)
            )
            and not any(
                has_input_for_period(person.simulation, name, month)
                for name in (
                    "medicaid_category_monthly",
                    "medicaid_child_home_care_active",
                )
                for month in months
            )
        ):
            return False
        return np.logical_or.reduce(
            [person("medicaid_child_home_care_active", month) for month in months]
        )
