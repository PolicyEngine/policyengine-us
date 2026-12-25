from policyengine_us.model_api import *


class la_fitap_loan_interest_income(Variable):
    value_type = float
    entity = Person
    label = "Interest received on loan repayments for Louisiana FITAP"
    definition_period = YEAR
    unit = USD
    reference = "https://public.powerdms.com/LADCFS/documents/399052#page=10"
    documentation = (
        "Annual portion of interest_income received on loans made to others. "
        "Include this amount in total interest as well. Exclude principal repayments."
    )
