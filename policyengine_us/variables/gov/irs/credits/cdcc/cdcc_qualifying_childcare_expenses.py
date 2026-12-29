from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
    tax_unit_parent_indices,
)
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    childcare_charge_allocation,
)


class cdcc_qualifying_childcare_expenses(Variable):
    value_type = float
    entity = TaxUnit
    label = "Childcare expenses that count for the child and dependent care credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/21#b_2_A",
        "https://www.law.cornell.edu/uscode/text/26/152#b_1",
    )

    def formula(tax_unit, period, parameters):
        childcare = tax_unit("tax_unit_childcare_expenses", period)
        # IRC 21(b)(2)(A)(ii) counts only expenses "for the care of a
        # qualifying individual". A return on which a filer can be claimed as
        # a dependent (outside the claimant filing exception) has no
        # qualifying child unless the child is incapable of self-care, so its
        # childcare expenses do not count otherwise. Individual charges
        # bound qualifying care even when a subsidy's allocation is unknown.
        person = tax_unit.members
        qualifying_child = person("is_cdcc_eligible", period) & person(
            "is_child", period
        )
        dependent_filer = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        usable, _, unassigned = childcare_charge_allocation(
            tax_unit, period, federal=True
        )
        if np.any(usable):
            # Care before the birthday counts. Disability entries alone do
            # not establish whether the person can care for themselves.
            age_limit = parameters(period).gov.irs.credits.cdcc.eligibility.child_age
            uncertain = (person("age", period) == age_limit) | (
                (
                    person("is_disabled", period)
                    | person("has_developmental_delay", period)
                )
                & ~person("is_incapable_of_self_care", period)
            )
            possible = person("is_cdcc_eligible", period) | uncertain
            charge = person("pre_subsidy_childcare_expenses", period).astype(np.float64)
            blank = np.signbit(charge)
            needs_care = qualifying_child & (person("age", period) < age_limit) & blank
            teen = (
                person("is_child", period)
                & person("is_tax_unit_dependent", period)
                & ~person("is_incapable_of_self_care", period)
                & (charge > 0)
            )
            if np.any(teen):
                # Mark the payer once even when several siblings lack charges.
                first, second = tax_unit_parent_indices(person, period)
                parents = np.concatenate((first[needs_care], second[needs_care]))
                linked = np.bincount(parents[parents >= 0], minlength=person.count) > 0
                flag = (
                    person("is_parent", period)
                    & (linked_child_count(person, period) == 0)
                    & person.tax_unit.any(needs_care & ~has_parent_ids(person, period))
                )
                possible = possible | (teen & (linked | flag))
            # The balance already excludes every entered charge, including
            # the teen's. Add it at most once for the whole return.
            missing = tax_unit.any(possible & blank)
            ceiling = tax_unit.sum(charge * possible) + missing * unassigned
            childcare = where(usable, min_(childcare, ceiling), childcare)
        return where(dependent_filer & ~tax_unit.any(qualifying_child), 0, childcare)
