from policyengine_us.model_api import *


class ky_medicaid_ltss_temporary_ssi_and_supplements(Variable):
    value_type = float
    entity = Person
    label = "Kentucky qualifying temporary institutional SSI and state supplements"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly temporary institutional SSI payments (e.g., 42 USC "
        "1382(e)(1)(G) temporary institutionalization continuation) and "
        "qualifying state supplementation payments excluded from Kentucky "
        "institutional Medicaid countable income under 907 KAR 20:035 "
        "section 3(7) and (9). Defaults to 0 each month."
    )
    reference = "https://apps.legislature.ky.gov/law/kar/titles/907/020/035/"

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return 0
