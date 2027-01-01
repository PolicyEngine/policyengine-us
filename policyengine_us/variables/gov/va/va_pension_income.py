from policyengine_us.model_api import *


class va_pension_income(Variable):
    value_type = float
    entity = Person
    label = "Need-based VA Veterans or Survivors Pension for SSI"
    unit = USD
    definition_period = YEAR
    default_value = -1
    uprating = "gov.ssa.uprating"
    reference = "https://secure.ssa.gov/poms.nsf/lnx/0500830302"
    documentation = (
        "Keep the full VA payment in veterans_benefits. Enter only the "
        "need-based Veterans or Survivors Pension here, excluding amounts in "
        "veterans_benefits_not_income_for_ssi. The rest is compensation for "
        "the person's own service. Enter zero for no pension. A negative "
        "value leaves the pension unstated and uses receives_veterans_pension."
    )
