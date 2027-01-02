from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    annual_charge_cents,
)


class ct_c4k_uniform_hourly_charges(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    default_value = False
    label = "Unassigned Connecticut Care 4 Kids charges have one hourly price"
    documentation = (
        "Set only if all care left after individual charges is billed at one "
        "price per requested hour and the reported hours cover all that care. "
        "Hours alone cannot distinguish free care or different prices."
    )
    reference = "https://www.ctoec.org/care-4-kids-regulations/#17b-749-13"


class ct_c4k(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = "ct_c4k_eligible"
    label = "Connecticut Care 4 Kids subsidy amount"
    documentation = (
        "Each eligible child's payment stops at a charge above 0 entered for that "
        "child in pre_subsidy_childcare_expenses, and one child's charge never "
        "pays for another child. A dependent of 18 or older with hours of care "
        "who isn't a parent keeps the charge entered for them too, including zero. "
        "With a confirmed single price, a dependent parent with hours of care "
        "also keeps a separate charge if all dependent charges together are "
        "less than the family bill. "
        "A disabled dependent parent who can care for themselves "
        "and is outside care with no requested hours can report the children's "
        "bill unless a child in care has a charge entered, including zero. What "
        "spm_unit_pre_subsidy_childcare_expenses holds beyond "
        "these charges goes to the children in care whose charge is left "
        "out. If none is left out, it goes to the children in care with a charge "
        "of 0, because that 0 may stand for an unknown charge. If every child in "
        "care has a charge above 0, it pays for nobody. The model can't tell "
        "whose care costs how much of it, so it normally shares the eligible "
        "children's part in proportion to their rates. With confirmed uniform "
        "pricing and complete hours, split unassigned charges by billed hours "
        "for dependents of any age and cap each eligible child's share separately. "
        "For a mix of eligible and ineligible recipients, exclude reported free "
        "care even if every recipient has a charge entered."
    )
    reference = (
        "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_17bSubtitle_17b-749Section_17b-749-13/",
        "https://www.ctoec.org/care-4-kids-regulations/#rates",
        "https://www.ctoec.org/care-4-kids-regulations/#17b-749-13",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ct.oec.c4k
        person = spm_unit.members
        eligible_child = person("ct_c4k_child_in_care", period)
        weekly_rate = person("ct_c4k_payment_rate", period)
        # A child is in care if eligible or if hours of care are entered.
        hours = person("childcare_hours_per_week", period.this_year)
        has_hours = hours > 0
        is_child = person("is_child", period.this_year)
        in_care = eligible_child | (is_child & has_hours)

        charge_name = "pre_subsidy_childcare_expenses"
        charge = person(charge_name, period)
        family_total = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        bill = where(family_total > 0, family_total, spm_unit.sum(charge))

        # Distinguish a dependent parent's own care from a bill they pay.
        # Check the parent signals even if another family supplied is_parent.
        disabled = person("is_disabled", period.this_year)
        incapable = person("is_incapable_of_self_care", period.this_year)
        dependent = person("is_tax_unit_dependent", period.this_year)
        needs_care = disabled | incapable
        pays = (
            person("is_tax_unit_head_or_spouse", period.this_year)
            | person("is_parent", period.this_year)
            | (person("own_children_in_household", period.this_year) > 0)
            | (linked_child_count(person, period.this_year) > 0)
        )
        # An omitted charge is -0.0, distinct from reported free care.
        entered = ~np.signbit(charge) & has_input_for_period(
            person.simulation, charge_name, period.this_year
        )
        # A disabled parent who can care for themselves and has no hours of care
        # pays the children's bill, unless a child in care has a charge.
        payer = (
            (dependent & disabled & ~incapable & pays)
            & ~(in_care | has_hours)
            & ~spm_unit.project(spm_unit.any(in_care & entered))
        )
        # A dependent of any age can have hours of care. Without a sign that
        # they are a parent, a charge entered for them is for that care.
        additional = dependent & has_hours
        uniform = spm_unit("ct_c4k_uniform_hourly_charges", period.this_year)
        # Parents may be paying for their children when dependent charges
        # together cover the bill. Compare annual cents before dividing by 12.
        cents = annual_charge_cents(person(charge_name, period.this_year))
        total = annual_charge_cents(
            spm_unit("spm_unit_pre_subsidy_childcare_expenses", period.this_year)
        )
        bill_cents = where(total > 0, total, spm_unit.sum(cents))
        assigned = spm_unit.sum(where(dependent & entered, cents, 0))
        own_care = (
            additional & pays & spm_unit.project(uniform & (assigned < bill_cents))
        )
        itemized = (
            entered
            & ~payer
            & (
                in_care
                | own_care
                | (dependent & needs_care)
                | ((is_child | needs_care | additional) & ~pays)
            )
        )
        own_charge = where(itemized, charge, 0)

        # 17b-749-13(a)(3) pays each eligible child the lesser of the rate and
        # the provider's charge. An ineligible child has no rate.
        child_cost = min_(weekly_rate * p.weeks_per_month, own_charge)
        itemized_cost = spm_unit.sum(child_cost)

        # The rest of the bill can't be told apart by child. It goes to the
        # children in care without a charge or, if there are none, to those with
        # a 0, which may stand for an unknown charge. Each of them counts the
        # same, but only the eligible children's part counts. That part is held
        # against the sum of their rates, which is the same as sharing it in
        # proportion to their rates.
        omitted = in_care & ~itemized
        other = where(
            spm_unit.project(spm_unit.any(omitted)),
            omitted,
            in_care & (own_charge == 0),
        )
        other_bill = max_(bill - spm_unit.sum(own_charge), 0)
        eligible_share = spm_unit.sum(other & eligible_child) / max_(
            spm_unit.sum(other), 1
        )
        other_rate = spm_unit.sum(where(other, weekly_rate, 0)) * p.weeks_per_month
        other_cost = min_(other_rate, other_bill * eligible_share)

        # A dependent of any age can have billed hours. Count those hours
        # only in the confirmed split, leaving the default estimate intact.
        recipients = other | (additional & ~itemized)
        mixed = spm_unit.any(recipients & eligible_child) & spm_unit.any(
            recipients & ~eligible_child
        )
        # Even when the default would fall back to zero entries, confirmed
        # free care contributes no hours to the price or the payment.
        unassigned = recipients & ~itemized
        complete = ~spm_unit.any(unassigned & ~has_hours)
        billed_hours = where(unassigned, hours, 0)
        total_hours = spm_unit.sum(billed_hours)
        price = other_bill / where(total_hours > 0, total_hours, 1)
        shares = billed_hours * spm_unit.project(price)
        hourly_cost = spm_unit.sum(min_(shares, weekly_rate * p.weeks_per_month))
        other_cost = where(
            uniform & complete & (mixed | spm_unit.any(unassigned)),
            hourly_cost,
            other_cost,
        )
        capped_cost = min_(itemized_cost + other_cost, bill)

        family_fee = spm_unit("ct_c4k_family_fee", period)
        return max_(capped_cost - family_fee, 0)
