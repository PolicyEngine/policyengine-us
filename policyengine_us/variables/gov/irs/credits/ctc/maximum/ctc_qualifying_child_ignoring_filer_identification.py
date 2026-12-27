from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.is_irs_qualifying_child import (
    fails_child_relationship_test,
)


def meets_ctc_child_tests_except_relationship(person, period, parameters):
    """Every Child Tax Credit child test but the relationship test.

    For reforms whose own child definition has no relationship test. The
    caller checks that the person is a tax unit dependent.
    """
    age = person("age", period)
    p = parameters(period).gov.irs.credits.ctc
    age_limit = p.amount.base.thresholds[-1]
    age_eligible = age < age_limit
    meets_identification_requirements = person(
        "meets_ctc_child_identification_requirements", period
    )
    # IRC 24(a) allows the credit only for a qualifying child for whom the
    # taxpayer is allowed a deduction under section 151. Under IRC
    # 152(b)(1) a taxpayer who can be claimed as a dependent is treated as
    # having no dependents, and on a joint return neither spouse may be
    # claimable (Publication 501, Dependent Taxpayer Test).
    filer_is_dependent = person.tax_unit(
        "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
    )
    return age_eligible & meets_identification_requirements & ~filer_is_dependent


class ctc_qualifying_child_ignoring_filer_identification(Variable):
    value_type = bool
    entity = Person
    label = "CTC-qualifying child, ignoring the filer identification requirements"
    documentation = (
        "Child meets the Child Tax Credit child tests, whether or not the "
        "filer meets the taxpayer identification requirements of IRC 24(e)(2) "
        "and 24(h)(7)(A)(i). The tests are the IRC 24(c) age limit, the "
        "IRC 152(c)(2) relationship test, the child "
        "social security number rule of IRC 24(h)(7)(A)(ii), and the IRC "
        "152(b)(1) rule that a filer who can be claimed as a dependent has no "
        "dependents. ctc_qualifying_child adds the filer test."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        # Subsections (a) and (c).
        "https://uscode.house.gov/us/usc/t26/s24/#c",
        "https://uscode.house.gov/us/usc/t26/s24/#h-7",
        "https://uscode.house.gov/us/usc/t26/s152/#b-1",
        "https://uscode.house.gov/us/usc/t26/s152/#c-2",
        # Publication 501, Dependent Taxpayer Test.
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=11",
    )

    def formula(person, period, parameters):
        return meets_ctc_child_tests_except_relationship(
            person, period, parameters
        ) & ~fails_child_relationship_test(person, period)
