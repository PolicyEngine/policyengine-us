from policyengine_us.model_api import *
from policyengine_us.tools.tax_unit_roles import dependents_on_return
from policyengine_us.tools.tin_inputs import has_taxpayer_number
from policyengine_us.variables.household.demographic.person.is_irs_qualifying_child import (
    fails_child_relationship_test,
)
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    meets_qualifying_relative_tests,
)


class ctc_adult_individual_maximum(Variable):
    value_type = float
    entity = Person
    label = "CTC maximum amount (adult dependent)"
    unit = USD
    documentation = (
        "The CTC entitlement in respect of this person as an adult dependent."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s24/#a",
        "https://uscode.house.gov/us/usc/t26/s24/#h",
        "https://uscode.house.gov/us/usc/t26/s24/#i",
        "https://uscode.house.gov/us/usc/t26/s152/#b-1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.credits.ctc
        dependent, _ = dependents_on_return(person, period)
        is_adult = person("ctc_child_individual_maximum", period) == 0
        dependent_has_tin = has_taxpayer_number(person, period)
        filer_meets_tin_requirement = person.tax_unit(
            "filer_meets_ctc_identification_requirements", period
        )
        # IRC 24(h)(4)(A) gives the credit for "each dependent of the taxpayer";
        # under IRC 152(b)(1) a return on which the filer (or, if joint,
        # either spouse) can be claimed as a dependent has no dependents.
        filer_is_dependent = person.tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        # A qualifying child can miss the child credit's age or SSN
        # test and still qualify here. Only relatives face the income test.
        claimable = person("is_irs_qualifying_child", period) | person(
            "is_qualifying_relative_dependent", period
        )
        # Both read the dependent flag, which another family's entry can leave
        # false. For a dependent restored above, test the conditions themselves.
        restored = dependent & ~person("is_tax_unit_dependent", period)
        if restored.any():
            limits = parameters(period).gov.irs.dependent.ineligible_age
            student = person("is_full_time_student", period)
            age_limit = where(student, limits.student, limits.non_student)
            child = (
                (person("age", period) < age_limit)
                | person("is_permanently_and_totally_disabled", period)
            ) & ~fails_child_relationship_test(person, period)
            # Another return's dependent who lived elsewhere for more than half
            # the year is not this one's (26 USC 152(c) and (e)).
            # tools/tax_unit_roles.py reads the same two entries.
            elsewhere = person(
                "claimed_as_dependent_on_another_return", period
            ) & ~person("eitc_child_lived_with_taxpayer_more_than_half_year", period)
            claimable = claimable | (
                restored
                & ~elsewhere
                & (child | meets_qualifying_relative_tests(person, period, parameters))
            )
        return (
            dependent
            * is_adult
            * claimable
            * dependent_has_tin
            * filer_meets_tin_requirement
            * ~filer_is_dependent
            * p.amount.adult_dependent
        )
