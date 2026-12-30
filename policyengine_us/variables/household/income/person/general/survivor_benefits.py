from policyengine_us.model_api import *


class survivor_benefits(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "survivor benefits"
    documentation = (
        "Survivor benefits other than Social Security survivor benefits. Enter "
        "each payment once: a survivor pension or annuity that is already in a "
        "pension or railroad input doesn't go here too, because programs add "
        "the inputs up."
    )
    unit = USD
    definition_period = YEAR
