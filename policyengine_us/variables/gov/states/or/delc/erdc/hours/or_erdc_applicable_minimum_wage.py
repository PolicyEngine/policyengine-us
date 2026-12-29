from policyengine_us.model_api import *


class or_erdc_applicable_minimum_wage(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    # An hourly wage holds in every month, so a yearly entry isn't divided.
    quantity_type = STOCK
    label = "Hourly minimum wage where the Oregon ERDC caretaker works"
    documentation = (
        "The Oregon minimum wage that applies at the caretaker's place of work. "
        "Oregon sets three regional wages, and the model doesn't know where a "
        "caretaker works. Zero, the default, applies no earnings limit to "
        "payable child care hours. An entry for one month holds until the next "
        "one in the same year."
    )
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0075",
        # January 2027 edition, PDF page 437
        "https://sharedsystems.dhsoha.state.or.us/DHSForms/Served/de2818.pdf#page=437",
        "https://www.oregon.gov/boli/workers/pages/minimum-wage.aspx",
    )
