from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.aabd.income.earned.il_aabd_earned_income_after_exemption_person import (
    earnings_after_schedule,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
)


def dependent_child(person, period):
    # Section 120.510(f)(1)-(3) retains the child's unearned income.
    year = period.this_year
    minor = person("age_in_month", period) < 18
    filer = person("is_tax_unit_head_or_spouse", year)
    child = minor & ~filer & person("is_tax_unit_dependent", year)
    if not child.any():
        return child
    # Require the same adult filer in the child's family and budget unit.
    families = person.family.reference_entity.members_entity_id
    units = person.spm_unit.reference_entity.members_entity_id
    adult_filer = filer & ~minor
    matched = np.zeros(person.count, dtype=bool)
    for row in group_member_indices(person.tax_unit):
        matched |= (
            (row >= 0)
            & adult_filer[row]
            & (families[row] == families)
            & (units[row] == units)
        )
    return child & matched


class il_hbwd_countable_income(Variable):
    value_type = float
    unit = USD
    entity = SPMUnit
    label = "Illinois Health Benefits for Workers with Disabilities countable income"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.335",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
        "https://hfs.illinois.gov/medicalprograms/hbwd/eligibility.html",
    )
    defined_for = "is_tax_unit_head_or_spouse"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        earned = person("il_hbwd_countable_earned_income", period)
        earned = where(dependent_child(person, period), 0, earned)
        unearned = person("il_hbwd_countable_unearned_income", period)
        p = parameters(period).gov.states.il.dhs.aabd.income.exemption
        remaining, _ = earnings_after_schedule(person, period, False, p)
        worker = person("il_hbwd_disability_eligible", period) & (
            person("il_hbwd_gross_earned_income", period) > 0
        )
        unused = where(worker, max_(p.flat - remaining, 0), 0)
        # Section 120.335(a)(1) excludes support from the disregard.
        # Keep gross receipts for premiums under 120.510(n)(1).
        support = max_(person("alimony_income", period), 0)
        deduction = min_(unused, max_(unearned - support, 0))
        return spm_unit.sum(earned + unearned - deduction)
