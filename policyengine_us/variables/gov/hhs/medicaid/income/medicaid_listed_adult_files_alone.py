from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    likely_different_generations,
    listed_parent_child,
    no_parent_entries,
    shares_claimed_children,
)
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
        "claiming no children. Otherwise count their children at home. "
        "Without parent IDs or child counts, infer successive generations "
        "only at an adult age gap of at least 18 years and with neither "
        "adult marked as the household head's unmarried partner."
    )
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)(1)",
        "https://uscode.house.gov/us/usc/t26/s6012/#a-1",
        "https://uscode.house.gov/us/usc/t26/s6012/#f",
        "https://uscode.house.gov/us/usc/t26/s152/#c-4-C",
    )

    def formula(person, period, parameters):
        listed_filer = person("medicaid_listed_adult_must_file", period)
        if not np.any(listed_filer):
            return listed_filer

        # IRC 152(c)(4)(C): a nonparent can claim the child only with
        # higher AGI. Otherwise count the child with the filing parent.
        child = listed_parent_child(person, period)
        claimed = person("medicaid_claimed_by_parent_in_tax_unit", period)
        has_child = linked_child_count(person, period, child & ~claimed) > 0
        # For children without links, avoid treating a likely partner
        # of the head as the parent of a grandchild.
        age = person("age", period)
        head_age = person.tax_unit.max(person("is_tax_unit_head", period) * age)
        shared = shares_claimed_children(person, period, child & claimed)
        extra_children = person(
            "own_children_in_household", period
        ) > linked_child_count(person, period)
        youngest = person.tax_unit.min(where(child, age, np.inf))
        inferred = (
            no_parent_entries(person, period)
            & likely_different_generations(person, period)
            & (age - youngest >= PARENT_AGE_GAP)
        )
        has_child |= (np.abs(head_age - age) >= PARENT_AGE_GAP) & (
            (extra_children & ~shared) | inferred
        )
        agi = person("medicaid_adjusted_gross_income_person", period).astype(np.float64)
        filers = person("is_tax_unit_head_or_spouse", period)
        filer_agi = person.tax_unit.sum(filers * agi)
        claims_child = has_child & (np.round(filer_agi - agi, 2) <= 0)
        return listed_filer & ~claims_child
