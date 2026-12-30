from policyengine_us.model_api import *


class me_ssp_private_adult_foster_home(Variable):
    value_type = bool
    entity = Person
    label = "Maine SSP private adult foster home resident"
    definition_period = MONTH
    defined_for = StateCode.ME
    documentation = (
        "The adult foster home is private, rather than a State or Waiver State "
        "Adult Foster Home. Applies only to the adult foster home arrangement."
    )
    reference = (
        "https://web.archive.org/web/20170217194251id_/https://www1.maine.gov/sos/cec/rules/10/144/ch332/144c332-sans-extras.doc",
        "https://regulations.justia.com/states/maine/10/144/chapter-332/part-12/section-144-332-12-4/",
    )
