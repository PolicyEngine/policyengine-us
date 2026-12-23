from policyengine_us.model_api import *


class co_denver_property_tax_relief_renter_eligible(Variable):
    value_type = float
    entity = SPMUnit
    label = "Eligible for the renter Denver Property Tax Relief"
    defined_for = "in_denver"
    definition_period = YEAR
    reference = (
        "https://denver.legistar1.com/denver/attachments/01a4c7e6-4957-4920-a318-d27e056e5f31.pdf#page=5",
        "https://denvergov.org/files/assets/public/v/1/housing-stability/documents/property-tax-relief-program-guidelines-2026.pdf#page=2",
        "https://denvergov.org/files/assets/public/v/1/housing-stability/documents/property-tax-relief-program-guidelines-2026.pdf#page=4",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.co.denver.dhs.property_tax_relief
        if not p.renter_eligible:
            return False

        # The renter's own age or disability counts, so test only the people who
        # pay the rent and their spouses.
        person = spm_unit.members
        renter = person.marital_unit.any(person("rent", period) > 0)
        elderly_or_disabled = person("is_co_denver_dhs_elderly_disabled", period)
        qualifies = spm_unit.any(renter & elderly_or_disabled)
        pays_rent = add(spm_unit, period, ["rent"]) > 0

        income = spm_unit("co_denver_property_tax_relief_income", period)
        renter_income_limit = spm_unit(
            "co_denver_property_tax_relief_renter_income_limit", period
        )

        renter_income_eligible = income <= renter_income_limit

        return pays_rent & qualifies & renter_income_eligible
