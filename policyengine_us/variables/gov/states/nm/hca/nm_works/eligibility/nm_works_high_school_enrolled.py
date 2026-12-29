from policyengine_us.model_api import *


class nm_works_high_school_enrolled(Variable):
    value_type = int
    entity = Person
    label = "Enrolled in high school for New Mexico Works"
    definition_period = MONTH
    # Core would divide a -1 stored for the year by twelve months.
    quantity_type = STOCK
    default_value = -1
    defined_for = StateCode.NM
    documentation = (
        "Enter true or 1 for months in which the student is enrolled in high "
        "school, including the graduation month, and false or 0 for other months. "
        "Standalone vocational or technical training outside high school does not "
        "qualify. The default, -1, means not stated: is_in_secondary_school then "
        "decides for the whole year."
    )
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0420.html"
