from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


class medicaid_household_income_member(Variable):
    value_type = float
    entity = Person
    label = "Countable person income for Medicaid MAGI household income"
    unit = USD
    documentation = (
        "The person's MAGI-based income (medicaid_magi_person) as counted in "
        "another member's household, or zero if 42 CFR 435.603(d)(2)(i) "
        "excludes it: for a child, or for a dependent of any age on a "
        "parent's return, who need not file. It can be negative; "
        "medicaid_household_income floors the household's total."
    )
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)"

    def formula(person, period, parameters):
        in_parents_household = person("medicaid_non_filer_child_age_eligible", period)
        # A dependent on a parent's filed return is in that parent's household.
        # Who files can't be worked out before the first modeled year.
        if period.start.year >= FIRST_MODELED_YEAR:
            in_parents_household = in_parents_household | (
                person("medicaid_claimed_by_parent_in_tax_unit", period)
                & person.tax_unit("medicaid_expects_to_file", period)
                & ~person("medicaid_has_known_claiming_tax_unit", period)
            )
        excluded = in_parents_household & ~person(
            "medicaid_person_is_required_to_file", period
        )

        return where(excluded, 0, person("medicaid_magi_person", period))
