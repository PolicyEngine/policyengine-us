from policyengine_us.model_api import *


class ak_nonimmigrant_status_allows_us_domicile(Variable):
    value_type = bool
    entity = Person
    label = "Nonimmigrant status permits U.S. domicile for the Alaska Permanent Fund Dividend"
    documentation = (
        "Set to true for a person coded NONIMMIGRANT whose status has no "
        "foreign residence requirement and permits them to adopt the United "
        "States as their domicile under 15 AAC 23.154(a)."
    )
    definition_period = YEAR
    default_value = False
    reference = "https://www.akleg.gov/basis/aac.asp#15.23.154"
