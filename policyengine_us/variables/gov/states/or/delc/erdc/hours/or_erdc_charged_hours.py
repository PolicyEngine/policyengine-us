from policyengine_us.model_api import *


class or_erdc_charged_hours(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = "hour"
    label = "Oregon ERDC hours of care the provider charges for"
    documentation = (
        "The hours billed for the month, rounded up to whole hours. Without a "
        "bill, the authorized hours."
    )
    defined_for = "or_erdc_eligible_child"
    reference = "https://www.oregon.gov/delc/providers/CCLD_Library/CCLD-1039-ERDC-Provider-Guide-EN.pdf#page=35"

    def formula(person, period, parameters):
        name = "or_erdc_monthly_billed_hours"
        billed_hours = person(name, period)
        missing_bill = person.get_holder(name).variable.default_value
        return where(
            billed_hours == missing_bill,
            person("or_erdc_monthly_care_hours", period),
            np.ceil(max_(billed_hours, 0)),
        )
