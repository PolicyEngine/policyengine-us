from policyengine_us.model_api import *


class mn_medicaid_ltss_is_month_of_institutional_discharge(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota Medicaid LTSS applicant is in month of institutional discharge"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a Minnesota institutional Medicaid LTSS applicant without a "
        "community spouse stops receiving LTCF services during the budget "
        "month. Under MN DHS EPM § 2.4.2.5, the LTC income calculation ends "
        "the month before discharge for an individual without a community "
        "spouse, so the community MA-ABD income calculation governs instead."
    )
    reference = "https://hcopub.dhs.state.mn.us/epm/2_4_2_5.htm"

    def formula(person, period, parameters):
        # Formula prevents a one-month input from carrying into later months.
        return False
