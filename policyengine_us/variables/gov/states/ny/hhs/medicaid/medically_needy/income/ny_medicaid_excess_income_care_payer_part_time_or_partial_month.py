from policyengine_us.model_api import *


class ny_medicaid_excess_income_care_payer_part_time_or_partial_month(Variable):
    value_type = bool
    entity = Person
    label = "New York Medicaid care payer worked part time or only part of the month"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.6",
        "https://otda.ny.gov/policy/directives/1991/ADM/91_ADM-08.pdf#page=7",
    )
    documentation = (
        "Report on the dependent whose care expense is entered. Set to true "
        "when the person paying for care worked part time or only part of "
        "this month. An unknown payer schedule uses the full monthly cap."
    )

    def formula(person, period, parameters):
        # Do not carry one month's work schedule into later months.
        return False
