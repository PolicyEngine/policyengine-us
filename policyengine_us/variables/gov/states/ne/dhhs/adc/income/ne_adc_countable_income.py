from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.adc.eligibility.ne_adc_countable_cash_assets import (
    grown_child_outside_unit,
)


class ne_adc_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nebraska ADC countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1726",
        "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1713",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_468.pdf/223",
    )
    defined_for = StateCode.NE

    def formula(spm_unit, period, parameters):
        earned = spm_unit("ne_adc_countable_earned_income", period)
        return earned + _unit_unearned_income(spm_unit, period)


def _unit_unearned_income(spm_unit, period):
    person = spm_unit.members
    income = person("tanf_gross_unearned_income", period)
    # 468 NAC 2-007.01 and 2-007.10, first full month after August 29, 2022.
    if period.start >= (2022, 9, 1):
        income = where(person("ssi", period) > 0, 0, income)
    # 468 NAC 3-001 budgets the unit's income. A grown child isn't in the unit.
    income = where(grown_child_outside_unit(person, period), 0, income)
    return spm_unit.sum(income)
