from policyengine_us.model_api import *


class ssi_public_income_maintenance_in_month(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    # Keep the yearly missing value from being divided by twelve.
    quantity_type = STOCK
    default_value = -1
    label = "Receives public income-maintenance payments in the month, for SSI"
    documentation = (
        "Enter all twelve months, with 1 for each month this person receives "
        "a payment listed in ssi_receives_public_income_maintenance and 0 "
        "for each month without one. If any month is missing, SSI uses the "
        "yearly answer for the whole year. Leave this blank for aid all year "
        "and enter true in ssi_receives_public_income_maintenance."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/20/416.1161",
        "https://www.law.cornell.edu/cfr/text/20/416.1163",
    )
