from policyengine_us.model_api import *


class md_ccs_local_market_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Maryland CCS weekly local market rate for a child's care"
    documentation = (
        "Enter zero for a zero market rate. An omitted rate (-1) lets CCS "
        "use that child's provider payment rate."
    )
    default_value = -1
    definition_period = MONTH
    defined_for = "md_ccs_eligible_child"
    reference = "https://regs.maryland.gov/us/md/exec/comar/13A.14.06.11"
