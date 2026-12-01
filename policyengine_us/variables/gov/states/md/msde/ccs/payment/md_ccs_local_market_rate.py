from policyengine_us.model_api import *


class md_ccs_local_market_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Maryland CCS weekly local market rate for a child's care"
    definition_period = MONTH
    defined_for = "md_ccs_eligible_child"
    reference = "https://regs.maryland.gov/us/md/exec/comar/13A.14.06.11"

    def formula(person, period, parameters):
        # Use the voucher rate when the local market rate is unavailable.
        return person("md_ccs_payment_rate", period)
