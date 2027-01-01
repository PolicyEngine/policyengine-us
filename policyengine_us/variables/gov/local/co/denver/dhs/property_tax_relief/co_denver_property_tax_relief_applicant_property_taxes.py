from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.co.denver.dhs.property_tax_relief._applicant import (
    qualifies_by_age_or_disability,
)
from policyengine_us.variables.gov.local.co.denver.dhs.property_tax_relief._constants import (
    FIRST_MODELED_YEAR,
)
from policyengine_us.variables.gov.local.co.denver.dhs.property_tax_relief.co_denver_property_tax_relief_income import (
    filers_dependent,
)


class co_denver_property_tax_relief_applicant_property_taxes(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = (
        "Property taxes paid by people who qualify for Denver Property Tax Relief "
        "as homeowners"
    )
    documentation = "Property taxes paid by a person who meets the age or disability test, or by their spouse. A minor dependent qualifies owners in the same SPM unit. A surviving spouse qualifies as the only adult."
    definition_period = YEAR
    reference = (
        # D.R.M.C. 53-497(b), formerly (d): the rebate can't exceed the taxes
        # "actually paid by the applicant".
        "https://denver.legistar1.com/denver/attachments/01a4c7e6-4957-4920-a318-d27e056e5f31.pdf#page=7",
        # PDF pages 2 and 4: who qualifies, and the applicant as "the individual
        # property owner occupant or tenant occupant".
        "https://denvergov.org/files/assets/public/v/1/housing-stability/documents/property-tax-relief-program-guidelines-2026.pdf#page=2",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.co.denver.dhs.property_tax_relief
        person = spm_unit.members
        adult = person("age", period) >= p.adult_age
        if period.start.year < FIRST_MODELED_YEAR:
            dependent = person("is_tax_unit_dependent", period)
        else:
            # A child filing separately can still be claimed, as in the
            # program's income test. Claimability alone is insufficient.
            dependent = filers_dependent(person, period, parameters) | person(
                "claimed_as_dependent_on_another_return", period
            )
        minor_dependent = dependent & ~adult
        # Count the child in the same unit whose income is tested.
        qualifies = qualifies_by_age_or_disability(
            person, period, p.adult_age
        ) | person.spm_unit.any(minor_dependent)
        if p.surviving_spouse_eligible:
            survivor = person("is_surviving_spouse", period)
            sole_adult = adult & (person.household.sum(adult) == 1)
            qualifies = qualifies | (survivor & sole_adult)
        # A negative amount isn't a payment, so it can't offset someone else's.
        paid = max_(person("real_estate_taxes", period), 0)
        return spm_unit.sum(paid * qualifies)
