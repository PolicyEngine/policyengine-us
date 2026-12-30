from policyengine_us.model_api import *


class social_security(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    definition_period = YEAR
    documentation = (
        "Social Security benefits, not including SSI. Income tax counts them "
        "less any benefits repaid during the year (IRC 86(d)(2)(A)). "
        "Repayments have no input of their own, so for income tax supply the "
        "components net of them."
    )
    reference = "https://www.law.cornell.edu/uscode/text/26/86#d_2"
    label = "Social Security"
    unit = USD
    adds = [
        "social_security_" + i
        for i in ["dependents", "disability", "retirement", "survivors"]
    ]
