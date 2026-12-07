from policyengine_us.model_api import *


class ma_medicaid_ltss_is_deductible_period_start(Variable):
    value_type = bool
    entity = Person
    label = "Massachusetts 6-month deductible period start month"
    documentation = (
        "True in the first month of a Massachusetts MassHealth 6-month "
        "institutional deductible period (the application month or qualifying "
        "retroactive start under 130 CMR 520.029-.031). When True, anchors the "
        "6-month deductible window to this month even if the initial eligibility "
        "determination occurs in a later month. Defaults to False each month."
    )
    definition_period = MONTH
    default_value = False
    reference = (
        "https://www.mass.gov/doc/emergency-adoption-date-filed-march-29-2024-6/download#page=48",
    )

    def formula(person, period, parameters):
        return False
