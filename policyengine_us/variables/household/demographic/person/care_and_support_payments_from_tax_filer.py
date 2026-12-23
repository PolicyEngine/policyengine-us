from policyengine_us.model_api import *


class care_and_support_payments_from_tax_filer(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = YEAR
    label = (
        "Amount of payments made by the tax filer for this person's care and support"
    )
    # The same series as care_and_support_costs, so that the filer's share
    # stays the same in later years.
    uprating = "gov.bls.cpi.cpi_u"
