from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.co.denver.dhs.property_tax_relief._applicant import (
    qualifies_by_age_or_disability,
)


class co_denver_property_tax_relief_applicant_rent(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Rent paid by people who qualify for Denver Property Tax Relief as renters"
    documentation = "Rent paid by a person who meets the age or disability test, or by their spouse. Rent that anyone else in the home pays doesn't count."
    definition_period = YEAR
    reference = (
        # D.R.M.C. 53-497(b), formerly (d): the rebate can't exceed the rent
        # "actually paid by the applicant".
        "https://denver.legistar1.com/denver/attachments/01a4c7e6-4957-4920-a318-d27e056e5f31.pdf#page=7",
        # PDF pages 2 and 4: who qualifies, and the applicant as "the individual
        # property owner occupant or tenant occupant".
        "https://denvergov.org/files/assets/public/v/1/housing-stability/documents/property-tax-relief-program-guidelines-2026.pdf#page=2",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        p = parameters(period).gov.local.co.denver.dhs.property_tax_relief
        qualifies = qualifies_by_age_or_disability(person, period, p.adult_age)
        # A negative amount isn't a payment, so it can't offset someone else's.
        paid = max_(person("rent", period), 0)
        return spm_unit.sum(paid * qualifies)
