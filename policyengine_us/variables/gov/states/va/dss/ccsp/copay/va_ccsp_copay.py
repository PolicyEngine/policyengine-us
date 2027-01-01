from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.ccsp.eligibility._va_ccsp_named_parents import (
    uncovered_children,
)
from policyengine_us.variables.gov.states.va.dss.ccsp.eligibility.va_ccsp_income_eligible import (
    income_by_unit,
)
from policyengine_us.variables.gov.states.va.dss.ccsp.va_ccsp_reimbursable_days import (
    payable_days,
)


class va_ccsp_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Virginia Child Care Subsidy Program family copayment"
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/admincode/title8/agency20/chapter790/section40/",
        "https://register.dls.virginia.gov/details.aspx?id=7091",
        # PDF pages 63-64, 123, 137
        "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=63",
        "https://budget.lis.virginia.gov/item/2025/1/HB1600/Chapter/1/125.10/",
        "https://register.dls.virginia.gov/details.aspx?id=11939",
    )

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("va_ccsp_countable_income", period)
        return _family_copay(spm_unit, period, parameters, countable_income)

    # The October 17 rule applies to the October model month.
    def formula_2018_10_01(spm_unit, period, parameters):
        income, _ = income_by_unit(spm_unit, period, parameters)
        countable_income = max_(income, 0)
        return _family_copay(spm_unit, period, parameters, countable_income)


def _family_copay(spm_unit, period, parameters, countable_income):
    p = parameters(period).gov.states.va.dss.ccsp.copay
    fpg = spm_unit("va_ccsp_fpg", period)

    # FPG ratio for copay bracket lookup
    fpg_ratio = np.divide(
        countable_income,
        fpg,
        out=np.zeros_like(countable_income),
        where=fpg > 0,
    )
    per_child_copay = p.per_child_scale.calc(fpg_ratio)

    # Count eligible children in paid care, capped at max_children.
    person = spm_unit.members
    eligible_child = person("va_ccsp_child_eligible", period)
    in_paid_care = payable_days(person, period) > 0
    # Out-of-state care has no payable rate and cannot add a copay.
    in_paid_care &= person("va_ccsp_daily_mrr", period) > 0
    in_paid_care &= ~uncovered_children(spm_unit, period, parameters)
    n_eligible_children = spm_unit.sum(eligible_child & in_paid_care)
    n_assessed = min_(n_eligible_children, p.max_children)

    total_from_scale = per_child_copay * n_assessed

    # Income cap
    income_cap = countable_income * p.income_cap_rate
    family_copay = min_(total_from_scale, income_cap)

    # TANF recipients exempt from copay
    is_tanf = spm_unit("is_tanf_enrolled", period)
    return where(is_tanf, 0, family_copay)
