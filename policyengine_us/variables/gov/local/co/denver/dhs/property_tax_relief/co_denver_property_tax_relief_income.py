from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.co.denver.dhs.property_tax_relief._applicant import (
    COLORADO_PAYMENTS,
    colorado_payment,
)


class co_denver_property_tax_relief_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Denver Property Tax Relief income"
    definition_period = YEAR
    reference = (
        "https://web.archive.org/web/20240803030400/https://denvergov.org/files/assets/public/v/2/denver-human-services/documents/property-tax-relief/dptr-instructions-2023.pdf#page=1",
        # PDF pages 3-5
        "https://denvergov.org/files/assets/public/v/1/housing-stability/documents/property-tax-relief-program-guidelines-2026.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.co.denver.dhs.property_tax_relief
        sources = p.income_sources
        other = [source for source in sources if source not in COLORADO_PAYMENTS]
        income = add(spm_unit, period, other)
        for benefit in COLORADO_PAYMENTS:
            if benefit in sources:
                paid = colorado_payment(spm_unit.members, period, parameters, benefit)
                income = income + spm_unit.sum(paid)
        return income
