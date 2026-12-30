from policyengine_us.model_api import *


class ny_medicaid_eligible_during_pregnancy(Variable):
    value_type = bool
    entity = Person
    label = (
        "Established New York Medicaid eligibility during the last completed pregnancy"
    )
    definition_period = YEAR
    documentation = (
        "True if Medicaid eligibility under Social Services Law 366(1)(b)(2) "
        "or (4) was established for any day of the last completed pregnancy. "
        "Presumptive screening alone does not establish this history. Enter "
        "it for each year in which continuation is being evaluated."
    )
    reference = "https://www.nysenate.gov/legislation/laws/SOS/366"
