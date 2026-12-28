from policyengine_us.model_api import *


class me_tanf_expected_delivery_date(Variable):
    value_type = date
    entity = Person
    label = "Medically substantiated expected delivery date for Maine TANF"
    documentation = (
        "Enter it for the whole year or for each month. Without it, months 7 to 10 "
        "of current_pregnancy_month count. With neither entry, pregnancy alone "
        "doesn't qualify for Maine TANF."
    )
    definition_period = MONTH
    default_value = date.min
    reference = "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=3"
