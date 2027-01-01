from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    childcare_charge_allocation,
    cdcc_teen_reporters,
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
        age_limit = parameters(period).gov.irs.credits.cdcc.eligibility.child_age
        reporters = cdcc_teen_reporters(person, period, qualifying_child, age_limit)
        usable, _, unassigned = childcare_charge_allocation(tax_unit, period, reporters)
        if np.any(usable):
            # Care before the birthday counts. Disability entries alone do
            # not establish whether the person can care for themselves.
            uncertain = (person("age", period) == age_limit) | (
                (
                    person("is_disabled", period)
                    | person("has_developmental_delay", period)
                )
                & ~person("is_incapable_of_self_care", period)
            )
            possible = person("is_cdcc_eligible", period) | uncertain
            charge = person("pre_subsidy_childcare_expenses", period).astype(np.float64)
            # Only an omitted charge (-0.0) can absorb the unassigned balance.
            missing = tax_unit.any(possible & np.signbit(charge))
            ceiling = (
                tax_unit.sum(charge * (possible | reporters)) + missing * unassigned
            )
            childcare = where(usable, min_(childcare, ceiling), childcare)
        return where(dependent_filer & ~tax_unit.any(qualifying_child), 0, childcare)
