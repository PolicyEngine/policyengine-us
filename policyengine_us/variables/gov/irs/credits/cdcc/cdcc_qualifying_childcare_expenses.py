from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    annual_charge_cents,
    cdcc_teen_reporters,
    childcare_charge_allocation,
    get_childcare_bill,
)


class cdcc_qualifying_childcare_expenses(Variable):
    value_type = float
    entity = TaxUnit
    label = "Childcare expenses that count for the child and dependent care credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/21#b_2_A",
        "https://www.law.cornell.edu/cfr/text/26/1.21-1#f",
        "https://www.law.cornell.edu/cfr/text/45/98.20#a_1",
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
            charge = person("pre_subsidy_childcare_expenses", period)
            entered = reported(person, "shares_childcare_bill", period)
            shares = ~person.spm_unit.any(entered) | person(
                "shares_childcare_bill", period
            )
            # Only an omitted charge (-0.0) can absorb the unassigned balance.
            missing = shares & np.signbit(charge)
            covered = possible | reporters
            ceiling = tax_unit.sum(annual_charge_cents(charge) * covered)
            ceiling += tax_unit.any(possible & missing) * annual_charge_cents(
                unassigned
            )

            # A subsidy can cover care on another return or care for an
            # older child outside this ceiling. Keep the gross ceiling if
            # any such person could have received the aid.
            spm_unit = tax_unit.spm_unit
            may_receive = (
                (person("age", period) < age_limit)
                | person("is_disabled", period)
                | person("is_incapable_of_self_care", period)
                | person("has_developmental_delay", period)
                | person("is_under_court_supervision", period)
            )
            has_cost = (charge > 0) | (
                missing & person.tax_unit.project(unassigned > 0)
            )
            candidates = may_receive & has_cost
            all_covered = spm_unit.sum(candidates) == tax_unit.sum(candidates & covered)
            gross = get_childcare_bill(spm_unit, period, minors_only=True)
            paid = spm_unit("childcare_expenses", period)
            aid = max_(annual_charge_cents(gross) - annual_charge_cents(paid), 0)
            ceiling = max_(ceiling - all_covered * aid, 0)
            childcare = where(usable, min_(childcare, ceiling / 100), childcare)
        return where(dependent_filer & ~tax_unit.any(qualifying_child), 0, childcare)
