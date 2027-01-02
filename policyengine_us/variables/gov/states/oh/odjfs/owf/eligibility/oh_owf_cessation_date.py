from policyengine_us.model_api import *


class oh_owf_cessation_date(Variable):
    value_type = date
    entity = SPMUnit
    label = "Date Ohio Works First participation ceased"
    definition_period = MONTH
    documentation = (
        "In the application month, enter the most recent date the same "
        "assistance group stopped participating in Ohio Works First. From "
        "October 2016, payments stop for months beginning on or after that "
        "date until reapplication, unless the group is enrolled."
    )
    reference = "https://codes.ohio.gov/ohio-revised-code/section-5107.10"
