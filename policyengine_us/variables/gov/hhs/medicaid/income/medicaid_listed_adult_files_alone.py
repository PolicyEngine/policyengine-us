from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    linked_child_count,
)


class medicaid_listed_adult_files_alone(Variable):
    value_type = bool
    entity = Person
    label = "Listed as a dependent, but alone on a return of their own for Medicaid"
    definition_period = YEAR
    documentation = (
        "A listed adult whose claim fails is alone if required to file and "
        "claiming no children. Otherwise count their children at home."
    )
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)(1)",
        "https://uscode.house.gov/us/usc/t26/s6012/#a-1",
        "https://uscode.house.gov/us/usc/t26/s6012/#f",
        "https://uscode.house.gov/us/usc/t26/s152/#c-4-C",
    )

    def formula(person, period, parameters):
        # As in medicaid_listed_claim_fails.
        if period.start.year < FIRST_MODELED_YEAR:
            return person.filled_array(False)
        # Nobody can claim this adult, so the threshold is a single filer's,
        # not a dependent's.
        irs = parameters(period).gov.irs
        standard = irs.deductions.standard
        exemption = irs.income.exemption
        age = person("age", period)
        aged = age >= standard.aged_or_blind.age_threshold
        threshold = (
            standard.amount.SINGLE
            + aged * standard.aged_or_blind.amount.SINGLE
            + (0 if exemption.suspended else exemption.amount)
        )
        gross_income = person("medicaid_irs_gross_income", period).astype(np.float64)
        # IRC 6012(f) requires income strictly above the threshold.
        excess = np.round(gross_income - threshold, 2)
        rule = irs.income.filing_requirement.standard_deduction_rule.applies
        must_file = where(rule, excess > 0, excess >= 0)
        listed_filer = person("medicaid_listed_claim_fails", period) & must_file
        if not np.any(listed_filer):
            return listed_filer

        # IRC 152(c)(4)(C): a nonparent can claim the child only with
        # higher AGI. Otherwise count the child with the filing parent.
        child = person("is_tax_unit_dependent", period) & ~person(
            "medicaid_claimed_by_parent_in_tax_unit", period
        )
        has_child = linked_child_count(person, period, child) > 0
        # For children without links, avoid treating a likely partner
        # of the head as the parent of a grandchild.
        head_age = person.tax_unit.max(person("is_tax_unit_head", period) * age)
        has_child |= (
            person("own_children_in_household", period)
            > linked_child_count(person, period)
        ) & (np.abs(head_age - age) >= PARENT_AGE_GAP)
        agi = person("medicaid_adjusted_gross_income_person", period).astype(np.float64)
        filers = person("is_tax_unit_head_or_spouse", period)
        filer_agi = person.tax_unit.sum(filers * agi)
        claims_child = has_child & (np.round(filer_agi - agi, 2) <= 0)
        return listed_filer & ~claims_child
