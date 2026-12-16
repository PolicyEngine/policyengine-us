from policyengine_us.model_api import *


class ny_medicaid_excess_income_subsequent_expenses(Variable):
    value_type = float
    entity = Person
    label = "Subsequent necessary care outside New York Medicaid coverage during a paid period"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.8",
        # PDF pages 7-8,16-17
        "https://healthweb-back.health.ny.gov/health_care/medicaid/publications/docs/adm/96adm15.pdf#page=7",
    )
    documentation = "Exclude amounts credited before payment and expenses for covered care at nonparticipating providers."

    def formula(person, period, parameters):
        # A single monthly report cannot carry forward to a later month.
        return 0
