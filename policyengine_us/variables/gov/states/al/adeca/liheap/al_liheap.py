from policyengine_us.model_api import *


def al_liheap_award(spm_unit, period, parameters, chart_amount):
    p = parameters(period).gov.states.al.adeca.liheap.payment
    # The monthly HUD allowance reduces the award, not countable income.
    # AL local allowance schedules are not encoded in the shared input;
    # an observed annual allowance can be supplied directly.
    allowance = spm_unit.household("hud_utility_allowance", period) / MONTHS_IN_YEAR
    regular_payment = max_(chart_amount - allowance, 0)
    # The plan pays the IIJA supplement "if funding is available"; the model
    # assumes the FY2026 award does not run out (see the supplement parameter).
    # Interpret the plan's "receives a Heating benefit" (or Cooling benefit)
    # as requiring a positive regular payment after the HUD adjustment. The
    # plan does not expressly address a regular payment reduced to zero.
    supplement = where(regular_payment > 0, p.iija_supplement, 0)
    return regular_payment + supplement


class al_liheap(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Alabama LIHEAP regular heating assistance"
    defined_for = StateCode.AL
    reference = (
        # PDF pages 22-23
        "https://adeca.alabama.gov/wp-content/uploads/FY-2026-LIHEAP-Manual-1.pdf#page=22",
        "https://liheapch.acf.gov/docs/2026/state-plans/AL_Plan_2026.pdf#page=10",
        # PDF pages 9-10, 34: sections 2.5, 2.6 and 16.1, matrix unchanged for FY2027
        "https://liheapch.acf.gov/docs/2027/state-plans/AL_Plan_2027.pdf#page=9",
    )

    def formula(spm_unit, period, parameters):
        eligible = spm_unit("al_liheap_eligible", period)
        base = spm_unit("al_liheap_base_payment", period)
        # The separate $50 high-need addition requires an agency decision
        # unavailable in existing inputs, so demographic traits alone do not
        # add it. Fixed regular payments have no cap at the reported heating
        # expense.
        return eligible * al_liheap_award(spm_unit, period, parameters, base)
