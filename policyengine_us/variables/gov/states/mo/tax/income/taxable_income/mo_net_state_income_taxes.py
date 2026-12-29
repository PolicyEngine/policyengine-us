from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.salt import (
    filer_real_estate_taxes,
)
from policyengine_us.tools.schedule_a_line_5a import line_5a_state_income_tax


class mo_net_state_income_taxes(Variable):
    value_type = float
    entity = TaxUnit
    label = "Missouri net state income taxes"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://dor.mo.gov/forms/MO-A_2021.pdf#page=2",
        "https://dor.mo.gov/forms/MO-A_2025.pdf#page=2",
        "https://revisor.mo.gov/main/OneSection.aspx?section=143.141&bid=7212",
    )
    defined_for = StateCode.MO

    def formula(tax_unit, period, parameters):
        # follows Form MO-A Part II and Part II worksheet logic:
        # Missouri adds back the state and local income tax actually included
        # in the federal itemized SALT deduction. The base is therefore the
        # federal SALT cap *after* the OBBBA income-based phase-down (the
        # salt_cap variable), not the static base cap
        # p.salt_and_real_estate.cap, which would otherwise over-state the
        # add-back for high earners whose federal SALT has phased down to the
        # $10,000 floor.
        salt_cap = tax_unit("salt_cap", period)

        # MO-A Part 2 lines 9 to 11: state and local income taxes on federal
        # Schedule A line 5a, less the earnings taxes on it. Line 5a holds no
        # income taxes after a sales tax election.
        uncapped_itax = line_5a_state_income_tax(tax_unit, period)
        # Worksheet line 1 is federal Schedule A line 5d: income taxes
        # (including local earnings taxes) or sales taxes, plus real estate and
        # personal property taxes.
        uncapped_salt = filer_real_estate_taxes(tax_unit, period) + add(
            tax_unit,
            period,
            [
                "state_and_local_sales_or_income_tax",
                "personal_property_tax_deduction",
            ],
        )

        ratio = np.zeros_like(uncapped_salt)
        mask = uncapped_salt != 0
        ratio[mask] = uncapped_itax[mask] / uncapped_salt[mask]

        # Pro-rate the income-tax share against the SALT actually deducted
        # federally after the phase-down (MO-A Part 2 worksheet).
        return where(uncapped_salt > salt_cap, salt_cap * ratio, uncapped_itax)
