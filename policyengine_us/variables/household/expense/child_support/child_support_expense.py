from policyengine_us.model_api import *


class child_support_expense(Variable):
    value_type = float
    entity = Person
    label = "Child support expense"
    unit = USD
    documentation = (
        "Legally mandated child support expenses. If only one parent lives in the "
        "home, leave out what this parent pays for a child who lives there."
    )
    definition_period = YEAR
    uprating = "gov.bls.cpi.cpi_u"
