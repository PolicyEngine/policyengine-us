from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.va.dss.ccsp.eligibility._va_ccsp_named_parents import (
    children_in_care,
    uncovered_children,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.va.dss.ccsp.va_ccsp_reimbursable_days import (
    payable_days,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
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
        # Charges entered for children in care come first, a free place
        # included. Whoever shares_childcare_bill names, or else the children
        # without a charge, split the rest. A parent's charge is the family's.
        year = period.this_year
        in_care = children_in_care(spm_unit, period)
        # A child whom the program doesn't cover, such as one of 13, can have a
        # charge or an entered share too. It isn't paid for the other children.
        parent = (linked_child_count(person, year) > 0) | (
            person("own_children_in_household", year) > 0
        )
        other_child = (person("age", year) < 18) & ~parent & ~in_care
        left_out = uncovered | (other_child & person.spm_unit.any(uncovered))
        priced = (in_care | other_child) & reports_childcare_charge(person, year)
        charges = priced * person("pre_subsidy_childcare_expenses", year) / 12
        answered = reported(person, "shares_childcare_bill", year)
        named = answered & person("shares_childcare_bill", year)
        others = in_care & ~answered
        splits = where(person.spm_unit.any(named), named, others) & ~priced
        rest = max_(expenses - spm_unit.sum(charges), 0)
        share = rest / max_(spm_unit.sum(splits), 1)
        excluded = spm_unit.sum(charges * left_out)
        excluded += share * spm_unit.sum(splits & left_out)
        expenses = max_(expenses - excluded, 0)
    monthly_mrr = spm_unit.sum(daily_mrr * reimbursable_days * eligible_child)
    capped_expenses = min_(expenses, monthly_mrr)
    return max_(capped_expenses - copay, 0)
