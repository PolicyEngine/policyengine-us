from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    unclaimable_unrelated_person,
)


class exemptions_count(Variable):
    value_type = int
    entity = TaxUnit
    label = "Number of tax exemptions"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Number of personal exemptions on the federal return: one for each "
        "filer who cannot be claimed as a dependent by another taxpayer, plus "
        "one for each dependent unless a filer can be claimed and the "
        "would-be claimant does not meet the filing exception."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t26/s151/#d-2",
        "https://uscode.house.gov/us/usc/t26/s152/#b-1",
        # Publication 501, Dependent Taxpayer Test.
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=11",
        # 2017 Form 1040, line 6a: "If someone can claim you as a dependent,
        # do not check box 6a"; instructions, line 6b: the spouse box only
        # if the "spouse can't be claimed as a dependent".
        "https://www.irs.gov/pub/irs-prior/f1040--2017.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2017.pdf#page=15",
    )

    def formula(tax_unit, period, parameters):
        excluded = unclaimable_unrelated_person(tax_unit.members, period, parameters)
        tax_unit_size = tax_unit("tax_unit_size", period) - tax_unit.sum(excluded)
        # IRC 151(d)(2): no exemption for a filer whom another taxpayer can
        # claim as a dependent.
        claimable_filer = tax_unit("head_or_spouse_is_dependent_elsewhere", period)
        own = tax_unit("head_spouse_count_not_dependent_elsewhere", period)
        # IRC 152(b)(1): such a filer has no dependents, unless the would-be
        # claimant is not required to file and files no return or only for a
        # refund (Publication 501, Dependent Taxpayer Test).
        no_dependents = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        dependents = where(no_dependents, 0, tax_unit("tax_unit_dependents", period))
        return where(claimable_filer, own + dependents, tax_unit_size)
