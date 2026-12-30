from policyengine_us.model_api import *


class me_ssp_application_date(Variable):
    value_type = date
    entity = Person
    label = "Maine SSP initial application date"
    definition_period = MONTH
    defined_for = StateCode.ME
    documentation = (
        "Date of initial application for a person living alone or with others, "
        "in an adult foster home or in a flat rate boarding home. Omit this "
        "date for an established award."
    )
    reference = (
        "https://web.archive.org/web/20170217194251id_/https://www1.maine.gov/sos/cec/rules/10/144/ch332/144c332-sans-extras.doc",
        "https://regulations.justia.com/states/maine/10/144/chapter-332/part-11/section-144-332-11-4/",
    )
