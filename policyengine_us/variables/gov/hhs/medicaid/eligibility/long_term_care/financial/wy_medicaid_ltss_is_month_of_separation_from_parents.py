from policyengine_us.model_api import *


class wy_medicaid_ltss_is_month_of_separation_from_parents(Variable):
    value_type = bool
    entity = Person
    label = "Wyoming minor is in the month of admission/separation from parents"
    definition_period = MONTH
    default_value = True
    documentation = (
        "Indicator that an unmarried Wyoming minor under age 18 entering an "
        "institutional long-term care facility is in the calendar month of "
        "admission/separation from the parental household. Under WY POL "
        "M901 #14, available parental income must be considered in the month "
        "of admission (unmodeled, failing closed to UNMODELED). Set False "
        "for post-admission continuing months, delayed initial applications "
        "in later months, or children not living with a parent prior to "
        "admission. Defaults to True so initial admission-month minor cases "
        "fail closed."
    )
    reference = "https://ecom.wyo.gov/m900-income/m901-counting-income"

    def formula(person, period, parameters):
        return True
