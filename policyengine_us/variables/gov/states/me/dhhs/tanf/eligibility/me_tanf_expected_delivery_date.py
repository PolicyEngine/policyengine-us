from policyengine_us.model_api import *


class me_tanf_expected_delivery_date(Variable):
    value_type = date
    entity = Person
    label = "Medically substantiated expected delivery date for Maine TANF"
    documentation = (
        "Enter it for the whole year or for one month. It also counts for the later "
        "months. Without it, months 7 to 10 of current_pregnancy_month count. An "
        "entry of that month for January alone goes on by itself through the ninth "
        "month. The same month entered again reads as one entry, unless a 0 stands in "
        "between. A 0 in a later month of the same year ends that pregnancy. "
        "With neither entry, pregnancy alone doesn't qualify for Maine TANF."
    )
    definition_period = MONTH
    default_value = date.min
    reference = "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=3"
