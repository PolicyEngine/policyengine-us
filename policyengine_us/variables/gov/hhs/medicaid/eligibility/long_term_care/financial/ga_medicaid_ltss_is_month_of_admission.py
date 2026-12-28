from policyengine_us.model_api import *


class ga_medicaid_ltss_is_month_of_admission(Variable):
    value_type = bool
    entity = MaritalUnit
    label = "Georgia spouses are in their shared admission month to institutional care"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True in the calendar month in which both spouses in a Georgia "
        "marital unit are admitted to institutional care (whether the same "
        "facility or separate facilities), where Georgia PAMMS §§ 2502-2503 "
        "and 2510 apply an unmodeled $3,000 couple resource limit before "
        "switching to individual $2,000 budgets in subsequent months. "
        "Defaults to false each month so an admission-month flag never "
        "carries into post-admission months."
    )
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2502/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2503/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2510/",
    )

    def formula(marital_unit, period, parameters):
        # A formula stops an admission-month flag from carrying into later months.
        return False
