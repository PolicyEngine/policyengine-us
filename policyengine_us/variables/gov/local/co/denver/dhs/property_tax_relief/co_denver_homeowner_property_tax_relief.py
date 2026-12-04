from policyengine_us.model_api import *


class co_denver_homeowner_property_tax_relief(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Denver Property Tax Relief for homeowners"
    defined_for = "co_denver_property_tax_relief_homeowner_eligible"
    definition_period = YEAR
    reference = (
        # Rule 1, Section 5(b): sliding scale between the base and maximum.
        "https://web.archive.org/web/20240804043816/https://denvergov.org/files/content/public/v/37/government/agencies-departments-offices/agencies-departments-offices-directory/denver-human-services/be-supported/additional-assistance/property-tax-relief/denver-property-tax-relief-program-year-2021-rules.pdf#page=4",
        # D.R.M.C. 53-497(b) before May 1, 2026: increase in proportion to the
        # gap between income and the income limit; 53-497(d), now (b): cap at
        # property taxes actually paid.
        "https://denver.legistar1.com/denver/attachments/01a4c7e6-4957-4920-a318-d27e056e5f31.pdf#page=7",
        # Rebate computation, PDF pages 5-6.
        "https://denvergov.org/files/assets/public/v/1/housing-stability/documents/property-tax-relief-program-guidelines-2026.pdf#page=5",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.co.denver.dhs.property_tax_relief
        income = spm_unit("co_denver_property_tax_relief_income", period)
        income_limit = spm_unit(
            "co_denver_property_tax_relief_homeowner_income_limit", period
        )
        # The rebate rises from the base amount at the income limit to the
        # maximum at zero income, in proportion to the share of the limit by
        # which income falls short of it (D.R.M.C. 53-497(b) before May 1,
        # 2026). The 2026 guidelines keep the sliding scale but give no slope.
        income_below_limit = max_(income_limit - income, 0)
        share_below_limit = np.divide(
            income_below_limit,
            income_limit,
            out=np.zeros_like(income_limit),
            where=income_limit > 0,
        )
        maximum = p.amount.homeowner
        scaled_amount = p.base_amount + (maximum - p.base_amount) * min_(
            share_below_limit, 1
        )
        property_taxes_paid = add(spm_unit, period, ["real_estate_taxes"])
        return min_(scaled_amount, property_taxes_paid)
