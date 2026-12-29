from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    nonresident_parent_claim,
)


class medicaid_uses_non_filer_rules(Variable):
    value_type = bool
    entity = Person
    label = "Uses Medicaid MAGI non-filer household rules"
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)(3)"

    def formula(person, period, parameters):
        is_tax_dependent = person("medicaid_is_tax_dependent", period)
        # 42 CFR 435.603(f)(1) asks who expects to file. Reading
        # files_return_for_aca_ptc here would create a cycle because
        # the credit depends on Medicaid eligibility.
        is_tax_filer = (
            person.tax_unit("medicaid_expects_to_file", period) & ~is_tax_dependent
        )
        dependent_exception = (
            person(
                "medicaid_tax_dependent_exception_other_than_spouse_or_child",
                period,
            )
            | person(
                "medicaid_tax_dependent_exception_living_with_both_parents",
                period,
            )
            | person(
                "medicaid_tax_dependent_exception_non_custodial_parent",
                period,
            )
        )

        # (f)(2)(iii) changes the child's household, not either filer's.
        known = person("medicaid_has_known_claiming_tax_unit", period)
        if np.any(known):
            dependent_exception |= known & nonresident_parent_claim(person, period)

        return (
            (~is_tax_filer & ~is_tax_dependent)
            | person("medicaid_uses_missing_claimant_fallback", period)
            | dependent_exception
        )
