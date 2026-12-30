from policyengine_us.model_api import *


class medicaid_child_home_care_financially_eligible(Variable):
    value_type = bool
    entity = Person
    label = (
        "Child meets Medicaid home care financial requirements in at least one month"
    )
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-42/section-435.225"
    documentation = (
        "Compare the reported child-only budget with the state institutional "
        "standards. Minnesota and Wisconsin disregard assets. New Hampshire "
        "uses its HC-CSD income determination and a separate resource test."
    )

    def formula_2026(person, period, parameters):
        return np.logical_or.reduce(
            [
                person("medicaid_child_home_care_financially_eligible_monthly", m)
                for m in period.get_subperiods(MONTH)
            ]
        )
