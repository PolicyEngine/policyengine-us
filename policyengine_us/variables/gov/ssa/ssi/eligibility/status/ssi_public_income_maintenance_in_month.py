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
        "Enter 1 for each month this person receives a payment listed in "
        "ssi_receives_public_income_maintenance and 0 for each month without "
        "one. A month that is left blank takes that yearly answer. For aid "
        "all year, leave every month blank and enter true there."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/20/416.1161",
        "https://www.law.cornell.edu/cfr/text/20/416.1163",
    )
