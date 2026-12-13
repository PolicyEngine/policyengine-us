from policyengine_us.model_api import *


class sd_medicaid_ltss_spouses_begin_services_in_same_month(Variable):
    value_type = bool
    entity = MaritalUnit
    label = (
        "Both South Dakota spouses begin institutional LTSS services in the same month"
    )
    definition_period = MONTH
    default_value = False
    documentation = (
        "Whether both spouses in a South Dakota married couple begin "
        "receiving institutional long-term care services in the same "
        "calendar month (regardless of whether they reside in the same "
        "facility or separate facilities). Under S.D. Admin. R. "
        "67:46:05:30 and 67:46:05:42(8), a $3,000 combined couple "
        "resource limit applies in the month both spouses begin "
        "receiving services, whereas spouses with different start "
        "months (even in the same facility) are evaluated under the "
        "$2,000 individual resource limit. When true, the modeled "
        "individual-budget pathway fails closed to UNMODELED. Defaults "
        "to false."
    )
    reference = (
        "https://sdlegislature.gov/Rules/Administrative/67:46:05:30",
        "https://sdlegislature.gov/Rules/Administrative/67:46:05:42",
    )

    def formula(marital_unit, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return False
