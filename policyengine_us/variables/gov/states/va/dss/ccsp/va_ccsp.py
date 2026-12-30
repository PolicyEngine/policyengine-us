from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.ccsp.eligibility._va_ccsp_named_parents import (
    children_in_care,
    uncovered_children,
)
from policyengine_us.variables.gov.states.va.dss.ccsp.va_ccsp_reimbursable_days import (
    payable_days,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    itemizes_childcare_charges,
)


class va_ccsp(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Virginia Child Care Subsidy Program benefit"
    definition_period = MONTH
    defined_for = "va_ccsp_eligible"
    reference = (
        "https://law.lis.virginia.gov/admincode/title8/agency20/chapter790/section40/",
        "https://law.lis.virginia.gov/admincode/title8/agency20/chapter790/section20/",
        "https://register.dls.virginia.gov/details.aspx?id=7091",
        # PDF pages 63-64, 87-88
        "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=63",
    )

    def formula(spm_unit, period, parameters):
        return _payment(spm_unit, period, parameters, True)

    # The October 17 rule applies to the October model month.
    def formula_2018_10_01(spm_unit, period, parameters):
        eligible_child = spm_unit.members("va_ccsp_child_eligible", period)
        return _payment(spm_unit, period, parameters, eligible_child)


def _payment(spm_unit, period, parameters, eligible_child):
    expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
    copay = spm_unit("va_ccsp_copay", period)
    person = spm_unit.members
    daily_mrr = person("va_ccsp_daily_mrr", period)
    reimbursable_days = max_(payable_days(person, period), 0)
    uncovered = uncovered_children(spm_unit, period, parameters)
    if np.any(uncovered):
        reimbursable_days = where(uncovered, 0, reimbursable_days)
        year = period.this_year
        charges = person("pre_subsidy_childcare_expenses", year)
        count = spm_unit.sum(children_in_care(spm_unit, period))
        excluded = where(
            itemizes_childcare_charges(spm_unit, year),
            spm_unit.sum(charges * uncovered) / 12,
            expenses * spm_unit.sum(uncovered) / max_(count, 1),
        )
        expenses = max_(expenses - excluded, 0)
    monthly_mrr = spm_unit.sum(daily_mrr * reimbursable_days * eligible_child)
    capped_expenses = min_(expenses, monthly_mrr)
    return max_(capped_expenses - copay, 0)
