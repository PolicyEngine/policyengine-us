from policyengine_us.model_api import *


class primary_residence_value(Variable):
    value_type = float
    entity = Person
    label = "Primary residence value"
    documentation = (
        "Enter only this person's share of the primary residence at market value."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
    uprating = "gov.bls.cpi.cpi_u"
    # VALP (property value) in the ACS PUMS data dictionary.
    reference = (
        "https://www.census.gov/programs-surveys/acs/microdata/documentation.html"
    )
