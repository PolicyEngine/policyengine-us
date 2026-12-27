from policyengine_us.model_api import *


class mn_ui_has_prior_benefit_account(Variable):
    """Set to 1 for a new account subject to the subsequent-work test after
    the prior benefit year expires, and 0 otherwise. An expired unpaid
    account that the claimant withdrew does not trigger this test.
    PolicyEngine cannot derive claim history from annual data, so this is a
    direct input.
    """

    value_type = int
    entity = Person
    label = "Minnesota UI claimant has a prior benefit account"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MN
    reference = "https://www.revisor.mn.gov/statutes/2026/cite/268.07"
