from policyengine_us.model_api import *


class wi_medicaid_worker_dependent_child(Variable):
    entity = Person
    value_type = bool
    label = "Dependent legal child for the Wisconsin MAPP fiscal group"
    definition_period = MONTH
    documentation = (
        "For a dependent age 18 report secondary or equivalent enrollment "
        "with expected completion before age 19. If no determination is "
        "supplied, use full-time student status as a proxy at that age. "
        "Parent links identify legal parents."
    )
    reference = "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/26/26.4.htm"
    defined_for = StateCode.WI

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.WI
        age = person("monthly_age", period)
        student = person("is_full_time_student", period.this_year)
        return (age < p.minor_age) | (
            (age >= p.minor_age) & (age < p.minor_age + 1) & student
        )
