from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_magi import (
    magi_household_income,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    one_time_energy_relief,
)


class aca_magi(Variable):
    value_type = float
    entity = TaxUnit
    label = "ACA-related modified AGI for this tax unit"
    definition_period = YEAR
    unit = USD
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/36B#d_2",
        "https://www.law.cornell.edu/cfr/text/26/1.36B-1#e_1",
    )
    documentation = (
        "Household income for the premium tax credit (IRC 36B(d)(2), 26 CFR "
        "1.36B-1(e)(1)): the taxpayer's modified AGI, both spouses' on a "
        "joint return, plus the modified AGI of other tax family members "
        "required to file. Use medicaid_magi unless a dependent falls outside "
        "the tax family or someone has taxable Alaska energy relief. Exclude "
        "that dependent, and count that relief, before flooring the total at "
        "zero. In those units a supplied medicaid_magi doesn't carry over, so "
        "supply aca_magi itself."
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        dependent = ~person("is_aca_filer", period)
        family = person("is_aca_tax_family_member", period)
        # medicaid_magi counts every dependent who must file and leaves out
        # Alaska's one-time energy relief, which is in the year's modified AGI.
        differs = tax_unit.any(
            (dependent & ~family)
            | (one_time_energy_relief(person, period, parameters) > 0)
        )
        medicaid_magi = tax_unit("medicaid_magi", period)
        if not differs.any():
            return medicaid_magi
        return where(
            differs,
            magi_household_income(
                tax_unit, period, parameters, family, count_energy_relief=True
            ),
            medicaid_magi,
        )
