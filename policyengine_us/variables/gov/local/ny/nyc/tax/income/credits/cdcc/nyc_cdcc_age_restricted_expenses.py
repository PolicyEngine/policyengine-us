from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.tax.income.credits.cdcc.ny_cdcc_max import (
    ny_childcare_allocation,
)
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    childcare_charge_allocation,
)


class nyc_cdcc_age_restricted_expenses(Variable):
    value_type = float
    entity = TaxUnit
    label = "Childcare expenses for children under NYC CDCC age limit"
    unit = USD
    definition_period = YEAR
    defined_for = "in_nyc"

    def formula(tax_unit, period, parameters):
        # IT-216 line 23 uses actual charges for children under four.
        # Estimate by child count when the bill cannot be allocated.

        # Get the CDCC parameter tree.
        p = parameters(period).gov.local.ny.nyc.tax.income.credits.cdcc

        children = tax_unit("tax_unit_children", period)
        person = tax_unit.members
        # NYC Admin Code 11-1706(e)(1) counts children "who are dependents of
        # the taxpayer"; a return on which the filer (or, if joint, either
        # spouse) can be claimed as a dependent has none (IRC 152(b)(1)).
        dependent_filer = person.tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        qualifying_child = (
            person("age", period) < p.child_age_restriction
        ) & ~dependent_filer
        qualifying_children = tax_unit.sum(qualifying_child)
        tax_unit_childcare_expenses = tax_unit("tax_unit_childcare_expenses", period)
        # avoid divide-by-zero warnings by not using where() function
        qualifying_child_share = np.zeros_like(children)
        mask = children > 0
        qualifying_child_share[mask] = qualifying_children[mask] / children[mask]
        estimated = tax_unit_childcare_expenses * qualifying_child_share
        allocation = childcare_charge_allocation(tax_unit, period)
        usable, exact, _ = allocation
        if not np.any(usable):
            return estimated
        charge = person("pre_subsidy_childcare_expenses", period)
        line_3a, net_known = ny_childcare_allocation(tax_unit, period, allocation)
        # If qualifying bills straddle the age limit, line 3a alone
        # cannot tell us how much aid went to each age group.
        billed = (charge > 0) & person("is_cdcc_eligible", period)
        younger = tax_unit.any(billed & qualifying_child)
        older = tax_unit.any(billed & ~qualifying_child)
        known_share = net_known & ~(younger & older)
        under_four = where(
            exact,
            tax_unit.sum(charge * qualifying_child),
            where(known_share, younger * line_3a, estimated),
        )
        return where(usable, min_(under_four, line_3a), estimated)
