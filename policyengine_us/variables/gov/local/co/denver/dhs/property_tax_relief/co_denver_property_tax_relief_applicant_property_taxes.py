from policyengine_us.model_api import *


class co_denver_property_tax_relief_applicant_property_taxes(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = (
        "Property taxes paid by people who qualify for Denver Property Tax Relief "
        "as homeowners"
    )
    documentation = "Property taxes paid by a person who meets the age or disability test, or by their spouse. A minor dependent in the home qualifies every owner who lives there. A surviving spouse qualifies as the only adult."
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
        elderly_or_disabled = person("is_co_denver_dhs_elderly_disabled", period)
        adult = person("age", period) >= p.adult_age
        minor_dependent = person("is_tax_unit_dependent", period) & ~adult
        qualifies = person.marital_unit.any(elderly_or_disabled) | person.spm_unit.any(
            minor_dependent
        )
        if p.surviving_spouse_eligible:
            survivor = person("is_surviving_spouse", period)
            sole_adult = adult & (person.household.sum(adult) == 1)
            qualifies = qualifies | (survivor & sole_adult)
        return spm_unit.sum(person("real_estate_taxes", period) * qualifies)
