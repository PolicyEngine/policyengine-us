from policyengine_us.model_api import *


class snap_expected_contribution(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    documentation = "Expected food contribution from SNAP net income"
    label = "SNAP expected food contribution"
    unit = USD
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2017/#a",
        # 7 CFR 273.10(e)(2)(ii)(A)(1).
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(2)(ii)(A)(1)",
    )

    def formula(spm_unit, period, parameters):
        expected_food_contribution = parameters(
            period
        ).gov.usda.snap.expected_contribution
        # snap_net_income is already in whole dollars per 7 CFR
        # 273.10(e)(1)(ii)(A), except in a state that keeps its cents.
        net_income = spm_unit("snap_net_income", period)
        # 7 CFR 273.10(e)(2)(ii)(A)(1): 30 percent of net income is rounded
        # up to the next higher dollar — the rounding option PolicyEngine
        # applies for all states. For whole-dollar maximum allotments this
        # matches the alternative of rounding the allotment down to the
        # nearest lower dollar (273.10(e)(2)(ii)(A)(2); 7 USC 2017(a)).
        # Round to cents first so float noise (e.g. 50 * 0.3 = 15.0000001)
        # does not push an exact dollar amount up to the next dollar.
        contribution = np.round(net_income * expected_food_contribution, 2)
        return np.ceil(contribution)
