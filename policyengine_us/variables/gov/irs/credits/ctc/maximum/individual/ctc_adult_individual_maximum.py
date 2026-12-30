from policyengine_us.model_api import *
from policyengine_us.tools.tin_inputs import has_taxpayer_number


class ctc_adult_individual_maximum(Variable):
    value_type = float
    entity = Person
    label = "CTC maximum amount (adult dependent)"
    unit = USD
    documentation = (
        "The CTC entitlement in respect of this person as an adult dependent."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://uscode.house.gov/us/usc/t26/s24/#a",
        "https://uscode.house.gov/us/usc/t26/s24/#h",
        "https://uscode.house.gov/us/usc/t26/s24/#i",
        "https://uscode.house.gov/us/usc/t26/s152/#b-1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.credits.ctc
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
        return (
            is_adult
            * claimable
            * dependent_has_tin
            * filer_meets_tin_requirement
            * ~filer_is_dependent
            * p.amount.adult_dependent
        )
