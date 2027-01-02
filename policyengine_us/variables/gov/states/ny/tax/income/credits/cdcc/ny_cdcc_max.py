from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.irs.credits.cdcc.cdcc_limit import credit_exclusion
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    annual_charge_cents,
    childcare_charge_allocation,
)


def ny_childcare_allocation(tax_unit, period, allocation):
    """IT-216 line 3a childcare and whether aid reduced qualifying charges."""
    childcare = tax_unit("tax_unit_childcare_expenses", period)
    usable, exact, unassigned = allocation
    if not np.any(usable):
        return childcare, False

    name = "cdcc_qualifying_childcare_expenses"
    qualifying = tax_unit(name, period)
    own_amount = True
    if has_input_for_period(tax_unit.simulation, name, period):
        own_amount = reported(tax_unit, name, period)
    # The federal ceiling can be a gross bound when another child could
    # receive the aid. Use it as a net bill only when it accounts for the
    # entire reduction on an itemized bill belonging to this return.
    person = tax_unit.members
    charges = annual_charge_cents(person("pre_subsidy_childcare_expenses", period))
    gross = tax_unit.sum(charges)
    eligible = tax_unit.sum(charges * person("is_cdcc_eligible", period))
    paid = annual_charge_cents(tax_unit.spm_unit("childcare_expenses", period))
    aid = gross - paid
    net_known = (
        usable
        & own_amount
        & (unassigned == 0)
        & (gross == tax_unit.spm_unit.sum(charges))
        & (aid > 0)
        & (eligible > 0)
        & (annual_charge_cents(qualifying) == max_(eligible - aid, 0))
    )
    # Line 3 column C excludes nonqualifying care even if we cannot
    # assign the aid. A federal input on another return can leave a
    # placeholder zero here, which supplies no ceiling for this return.
    has_child = tax_unit.any(
        person("is_cdcc_eligible", period) & person("is_child", period)
    )
    bounded = usable & has_child & own_amount
    line_3a = where(exact | net_known, qualifying, childcare)
    return where(bounded, min_(line_3a, qualifying), line_3a), net_known


def ny_childcare_expenses(tax_unit, period):
    allocation = childcare_charge_allocation(tax_unit, period)
    return ny_childcare_allocation(tax_unit, period, allocation)[0]


class ny_cdcc_max(Variable):
    value_type = float
    entity = TaxUnit
    label = "Maximum NY CDCC"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/606",  # (c)
        "https://www.tax.ny.gov/pdf/2021/inc/it216i_2021.pdf#page=5",
        "https://www.tax.ny.gov/pdf/2022/inc/it216i_2022.pdf#page=4",
    )

    def formula(tax_unit, period, parameters):
        ny_cdcc = parameters(period).gov.states.ny.tax.income.credits.cdcc
        count_eligible = tax_unit("count_cdcc_eligible", period)
        # Form IT-216 line 5 caps the total qualified expenses (line 3a) at the
        # New York amount for the number of qualifying persons, not at the
        # federal Form 2441 limit.
        cdcc_expenses = ny_childcare_expenses(tax_unit, period) + add(
            tax_unit, period, ["care_expenses"]
        )
        ny_cap = ny_cdcc.max.calc(count_eligible)
        # Line 5 also takes line 3b (Worksheet 1, line 16): the smaller of the
        # New York cap and the expenses, each less the excluded employer
        # dependent care benefits (line 13). If zero or less, no credit.
        exclusion = credit_exclusion(tax_unit, period, parameters)
        # 2021 IT-216 Worksheet 1, line 11 uses New York's exclusion limit.
        exclusion = exclusion - tax_unit("ny_dependent_care_addback", period)
        line_5 = max_(min_(cdcc_expenses, ny_cap) - exclusion, 0)
        lower_earnings = tax_unit("min_head_spouse_earned", period)
        return min_(line_5, lower_earnings)
