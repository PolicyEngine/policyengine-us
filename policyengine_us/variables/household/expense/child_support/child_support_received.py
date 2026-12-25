from policyengine_us.model_api import *


class child_support_received(Variable):
    value_type = float
    entity = Person
    label = "Child support receipt"
    unit = USD
    documentation = (
        "Value of child support benefits received. It may be entered for the "
        "child it is paid for or for the parent who receives it. SSI counts "
        "it as the child's income when the model can identify the child it "
        "is for (ssi_child_support_income). Support stays with the recipient "
        "when that person counts as a child for SSI."
    )
    definition_period = YEAR
    uprating = "gov.bls.cpi.cpi_u"
