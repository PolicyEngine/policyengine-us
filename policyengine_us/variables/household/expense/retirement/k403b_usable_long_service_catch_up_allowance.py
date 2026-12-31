from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.retirement._elective_deferral_scales import (
    contribution_parts,
    reaches_regular_limit,
)


class k403b_usable_long_service_catch_up_allowance(Variable):
    value_type = float
    entity = Person
    label = (
        "403(b) long-service allowance if the 403(b) deferrals reach the regular limit"
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-26/section-1.403(b)-4#p-1.403(b)-4(c)(3)",
        "https://www.ecfr.gov/current/title-26/section-1.403(b)-11#p-1.403(b)-11(a)",
    )

    def formula(person, period, parameters):
        # The test starts with taxable years after December 31, 2008.
        return max_(person("k403b_long_service_catch_up_allowance", period), 0)

    def formula_2009(person, period, parameters):
        allowance = max_(person("k403b_long_service_catch_up_allowance", period), 0)
        # The rule asks for the 403(b) deferrals themselves. If both plans exceed
        # the limit, the person chooses which one returns the excess, 26 U.S.C.
        # 402(g)(2)(A), so the model's proportional cut doesn't decide.
        p = parameters(period).gov.irs.gross_income.retirement_contributions
        ft, t = contribution_parts(person, period, "traditional_403b_contributions")
        fr, r = contribution_parts(person, period, "roth_403b_contributions")
        reached = reaches_regular_limit(
            ft + t,
            fr + r,
            getattr(p.limit, "401k"),
        )
        return where(reached, allowance, 0)
