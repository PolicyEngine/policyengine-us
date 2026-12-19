from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.co.denver.dhs.property_tax_relief._co_denver_property_tax_relief_scaled_amount import (
    co_denver_property_tax_relief_household_eligible_units,
    co_denver_property_tax_relief_scaled_amount,
)


class co_denver_homeowner_property_tax_relief(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Denver Property Tax Relief for homeowners"
    defined_for = "co_denver_property_tax_relief_homeowner_eligible"
    definition_period = YEAR
    reference = (
        # Rule 1, Section 5(b): sliding scale between the base and maximum,
        # rounded to the nearest whole dollar.
        "https://web.archive.org/web/20240804043816/https://denvergov.org/files/content/public/v/37/government/agencies-departments-offices/agencies-departments-offices-directory/denver-human-services/be-supported/additional-assistance/property-tax-relief/denver-property-tax-relief-program-year-2021-rules.pdf#page=4",
        # D.R.M.C. 53-497(b) before May 1, 2026: increase in proportion to the
        # gap between income and the income limit, then round to the whole
        # dollar; 53-497(d), now (b): cap at property taxes actually paid.
        "https://denver.legistar1.com/denver/attachments/01a4c7e6-4957-4920-a318-d27e056e5f31.pdf#page=7",
        # Rebate computation, PDF pages 5-6.
        "https://denvergov.org/files/assets/public/v/1/housing-stability/documents/property-tax-relief-program-guidelines-2026.pdf#page=5",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.co.denver.dhs.property_tax_relief
        income_limit = spm_unit(
            "co_denver_property_tax_relief_homeowner_income_limit", period
        )
        scaled_amount = co_denver_property_tax_relief_scaled_amount(
            spm_unit, period, parameters, income_limit, p.amount.homeowner
        )
        if period.start.year >= 2025:
            scaled_amount = (
                scaled_amount
                / co_denver_property_tax_relief_household_eligible_units(
                    spm_unit, period
                )
            )
        # The cap applies to the rounded amount (D.R.M.C. 53-497(d), now (b)).
        property_taxes_paid = add(spm_unit, period, ["real_estate_taxes"])
        return min_(scaled_amount, property_taxes_paid)
