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
        # The owner's own age, disability or loss of a spouse counts, or a minor
        # dependent in the home, so someone who qualifies has to pay some of the
        # property taxes.
        applicant_pays_property_taxes = (
            spm_unit("co_denver_property_tax_relief_applicant_property_taxes", period)
            > 0
        )

        income = spm_unit("co_denver_property_tax_relief_income", period)
        homeowner_income_limit = spm_unit(
            "co_denver_property_tax_relief_homeowner_income_limit", period
        )

        return applicant_pays_property_taxes & (income <= homeowner_income_limit)
