from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.tools.tin_inputs import has_taxpayer_number
from policyengine_us.variables.gov.irs.credits.cdcc.cdcc_limit import (
    credit_exclusion,
)
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    childcare_charge_allocation,
)


def identified_care_expenses(tax_unit, period):
    """Leave out bills that the entries show to be for a person without a TIN.

    Section 21(e)(10). cdcc_limit lowers the dollar limit separately.
    """
    expenses = tax_unit("cdcc_qualified_care_expenses", period)
    person = tax_unit.members
    turning = person("cdcc_child_turning_13", period)
    # With no other qualifying person the shared expense calculation
    # returns zero. Only restore this child's own pre-birthday charges.
    only_turning = tax_unit.any(turning) & (
        tax_unit("count_cdcc_eligible", period) == 0
    )
    if only_turning.any():
        name = "pre_subsidy_childcare_expenses"
        own = turning & reported(person, name, period)
        charges = tax_unit.sum(own * person(name, period))
        paid = tax_unit("cdcc_qualifying_childcare_expenses", period)
        expenses = where(only_turning, max_(0, min_(charges, paid)), expenses)
    tin = has_taxpayer_number(person, period)
    if tin.all():
        return expenses
    eligible = person("is_cdcc_eligible", period) | turning
    missing = eligible & ~tin
    child = person("is_child", period)
    childcare = tax_unit("cdcc_qualifying_childcare_expenses", period)
    adult_care = tax_unit.sum(person("care_expenses", period))
    # Preserve a pooled bill when it could cover an identified recipient.
    # Individual charges can still bound that recipient's share before aid.
    usable, _, unassigned = childcare_charge_allocation(tax_unit, period)
    if np.any(usable):
        charge = person("pre_subsidy_childcare_expenses", period)
        ceiling = tax_unit.sum(charge * ~missing) + unassigned
        childcare = where(usable, min_(childcare, ceiling), childcare)
    childcare = where(
        tax_unit.any(missing & child) & ~tax_unit.any(eligible & tin & child),
        0,
        childcare,
    )
    adult_care = where(
        tax_unit.any(missing & ~child) & ~tax_unit.any(eligible & tin & ~child),
        0,
        adult_care,
    )
    return where(
        tax_unit.any(missing), min_(expenses, childcare + adult_care), expenses
    )


class cdcc_relevant_expenses(Variable):
    value_type = float
    entity = TaxUnit
    label = "CDCC-relevant care expenses"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s21/#c",
        "https://uscode.house.gov/us/usc/t26/s21/#d-1",
        "https://www.irs.gov/pub/irs-prior/f2441--2017.pdf#page=2",
        "https://www.irs.gov/pub/irs-prior/f2441--2021.pdf#page=2",
        "https://www.irs.gov/pub/irs-prior/f2441--2025.pdf#page=2",
    )

    def formula(tax_unit, period, parameters):
        # Form 2441 line 30 excludes expenses paid with the benefits already
        # excluded under section 129; line 29 separately reduces the dollar cap.
        expenses = max_(
            identified_care_expenses(tax_unit, period)
            - credit_exclusion(tax_unit, period, parameters),
            0,
        )
        cdcc_limit = tax_unit("cdcc_limit", period)
        eligible_capped_expenses = min_(expenses, cdcc_limit)
        # cap further to the lowest earnings between the taxpayer and spouse
        return min_(
            eligible_capped_expenses,
            tax_unit("cdcc_credit_earned_income_limit", period),
        )
