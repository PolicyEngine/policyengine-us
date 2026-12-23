from policyengine_us.model_api import *


class co_denver_property_tax_relief_homeowner_eligible(Variable):
    value_type = float
    entity = SPMUnit
    label = "Eligible for the homeowner Denver Property Tax Relief"
    defined_for = "in_denver"
    definition_period = YEAR
    reference = (
        "https://denver.legistar1.com/denver/attachments/01a4c7e6-4957-4920-a318-d27e056e5f31.pdf#page=5",
        "https://denvergov.org/files/assets/public/v/1/housing-stability/documents/property-tax-relief-program-guidelines-2026.pdf#page=2",
        "https://denvergov.org/files/assets/public/v/1/housing-stability/documents/property-tax-relief-program-guidelines-2026.pdf#page=4",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.co.denver.dhs.property_tax_relief
        person = spm_unit.members
        # The owner's own age, disability or loss of a spouse counts, so test only
        # the people who pay the property taxes and their spouses.
        homeowner = person.marital_unit.any(person("real_estate_taxes", period) > 0)
        pays_property_taxes = add(spm_unit, period, ["real_estate_taxes"]) > 0
        adult = person("age", period) >= p.adult_age
        has_minor_dependent = spm_unit.any(
            person("is_tax_unit_dependent", period) & ~adult
        )
        elderly_or_disabled = person("is_co_denver_dhs_elderly_disabled", period)
        qualifies = spm_unit.any(homeowner & elderly_or_disabled) | has_minor_dependent
        if p.surviving_spouse_eligible:
            survivor = person("is_surviving_spouse", period)
            sole_adult = adult & (person.household.sum(adult) == 1)
            qualifies = qualifies | spm_unit.any(homeowner & survivor & sole_adult)

        income = spm_unit("co_denver_property_tax_relief_income", period)
        homeowner_income_limit = spm_unit(
            "co_denver_property_tax_relief_homeowner_income_limit", period
        )

        return pays_property_taxes & qualifies & (income <= homeowner_income_limit)
