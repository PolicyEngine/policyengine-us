from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.tax.income.ar_income_tax_helpers import (
    low_income_table_income,
)
from policyengine_us.variables.gov.states.ar.tax.income.ar_uses_low_income_tax_tables import (
    uses_low_income_tax_tables,
)


class ar_net_taxable_income_joint(Variable):
    value_type = float
    entity = Person
    label = "Arkansas net taxable income when married filing jointly"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.dfa.arkansas.gov/wp-content/uploads/2024_AR1000F_and_AR1000NR_Instructions.pdf",
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-5/section-26-51-501/",
    )
    defined_for = StateCode.AR

    def formula(person, period, parameters):
        taxable_income = person("ar_taxable_income_joint", period)
        tax_unit = person.tax_unit.reference_entity
        uses_low = tax_unit.project(
            uses_low_income_tax_tables(tax_unit, period, parameters)
        )
        # When the low income table is used, the standard deduction
        # is built in, so use AGI instead of taxable income.
        is_head = person("is_tax_unit_head", period)
        total_agi = is_head * low_income_table_income(person.tax_unit, period)
        return where(uses_low, total_agi, taxable_income)
