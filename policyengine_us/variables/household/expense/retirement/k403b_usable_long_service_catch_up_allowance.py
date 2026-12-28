import numpy as np

from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.retirement._elective_deferral_scales import (
    elective_deferral_scales,
)


class k403b_usable_long_service_catch_up_allowance(Variable):
    value_type = float
    entity = Person
    label = "403(b) long-service allowance usable after deferral limits"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-26/section-1.403(b)-4#p-1.403(b)-4(c)(3)"
    )

    def formula(person, period, parameters):
        allowance = max_(person("k403b_long_service_catch_up_allowance", period), 0)
        _, _, _, deferrals = elective_deferral_scales(
            person, period, parameters, allowance
        )
        p = parameters(period).gov.irs.gross_income.retirement_contributions
        regular = getattr(p.limit, "401k")
        # Compare cents after both the pretax cap and Roth restoration.
        return where(np.rint(deferrals * 100) >= np.rint(regular * 100), allowance, 0)
