from policyengine_us.model_api import *


class or_erdc_provider_bills_by_hour(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    # Without this, an entry for one month also holds for later months.
    calculate_output = calculate_output_add
    label = "Child's provider bills the Oregon ERDC program by the hour"
    documentation = (
        "True if the charge is an hourly rate times the hours billed. Then only the "
        "payable hours count. Enter each month with an hourly bill, or the whole "
        "year. In a month without an entry the charge is a flat monthly fee, which "
        "counts whole up to the rate limit."
    )
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0075",
        "https://www.oregon.gov/delc/providers/CCLD_Library/CCLD-1039-ERDC-Provider-Guide-EN.pdf#page=47",
    )
