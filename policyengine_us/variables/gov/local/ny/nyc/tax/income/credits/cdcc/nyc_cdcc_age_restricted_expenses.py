from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.irs.income.adjusted_earnings import (
    earnings_before_se_tax_deduction,
)
from policyengine_us.variables.gov.states.ny.tax.income.credits.cdcc.ny_cdcc_max import (
    ny_childcare_allocation,
)
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    annual_charge_cents,
    childcare_charge_allocation,
    get_childcare_bill,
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
        usable, exact, unassigned = allocation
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
        net = annual_charge_cents(line_3a)
        paid = annual_charge_cents(tax_unit_childcare_expenses)
        # A ceiling can also reduce line 3a without identifying who
        # received the aid, even when no child under four has a bill.
        reduced = usable & ~exact & ~net_known & (net < paid)
        mixed = (net_known & younger & older) | reduced
        if np.any(mixed):
            # Preserve the child-count credit through the state expense
            # and earnings limits and Worksheet 2's uncapped line 3a.
            ny = parameters(period).gov.states.ny.tax.income.credits.cdcc
            count = tax_unit("count_cdcc_eligible", period)
            if ny.decoupled.in_effect:
                # Tax Law 606(c-2)(2)(C), (D): before the SE tax deduction,
                # without deemed earnings for a student or disabled spouse.
                cap = ny.decoupled.expense_cap.calc(count)
                wages = max_(0, earnings_before_se_tax_deduction(person, period))
                head = tax_unit.sum(wages * person("is_tax_unit_head", period))
                spouse = tax_unit.sum(wages * person("is_tax_unit_spouse", period))
                earned = where(
                    tax_unit("tax_unit_is_joint", period), min_(head, spouse), head
                )
            else:
                cap = ny.max.calc(count)
                earned = tax_unit("min_head_spouse_earned", period)
            limit = annual_charge_cents(min_(cap, earned))
            adult = annual_charge_cents(add(tax_unit, period, ["care_expenses"]))
            total = net + adult
            capped = min_(total, limit)
            target = np.zeros_like(net)
            mask = mixed & (capped > 0)
            target[mask] = (
                total[mask]
                * qualifying_child_share[mask]
                * min_(paid + adult, limit)[mask]
                / capped[mask]
            )
            # At most all of the aid went to the younger children.
            bills = annual_charge_cents(charge)
            young = tax_unit.sum(bills * billed * qualifying_child)
            upper = min_(young, net)
            aid = tax_unit.sum(bills * billed) - net
            if np.any(reduced):
                spm_unit = tax_unit.spm_unit
                household_paid = annual_charge_cents(
                    spm_unit("childcare_expenses", period)
                )
                gross = get_childcare_bill(spm_unit, period, minors_only=True)
                aid = where(
                    reduced, max_(annual_charge_cents(gross) - household_paid, 0), aid
                )
                # Only a missing charge on a child sharing the bill can
                # increase line 23. An explicit zero means free care.
                entered = reported(person, "shares_childcare_bill", period)
                shares = ~person.spm_unit.any(entered) | person(
                    "shares_childcare_bill", period
                )
                missing = shares & np.signbit(charge)
                extra = tax_unit.any(qualifying_child & missing) * annual_charge_cents(
                    unassigned
                )
                upper = min_(young + extra, net)
            lower = max_(young - aid, 0)
            estimated = where(mixed, np.clip(target, lower, upper) / 100, estimated)
        under_four = where(
            exact,
            tax_unit.sum(charge * qualifying_child),
            where(known_share, younger * line_3a, estimated),
        )
        return where(usable, min_(under_four, line_3a), estimated)
