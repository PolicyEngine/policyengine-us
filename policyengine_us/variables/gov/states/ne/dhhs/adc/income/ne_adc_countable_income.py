from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.adc.eligibility._pregnancy import (
    outside_unborn_unit,
)
from policyengine_us.variables.gov.states.ne.dhhs.adc.income.ne_adc_gross_earned_income import (
    nonparent_grandparent,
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
        return earned + _unit_unearned_income(spm_unit, period, parameters)


def _unit_unearned_income(spm_unit, period, parameters):
    person = spm_unit.members
    income = person("tanf_gross_unearned_income", period)
    # 468 NAC 2-007.01 and 2-007.10, first full month after August 29, 2022.
    if period.start >= (2022, 9, 1):
        year = period.this_year
        receives_ssi = person("ssi", period) > 0
        parent = person("is_parent", year)
        # 468 NAC 2-007.02 includes a specified relative's spouse's
        # income. TANF gross unearned income already omits SSI itself.
        grandparent = (
            person("ne_adc_unit_member", period)
            & person("is_grandparent_raising_grandchild", year)
            & ~parent
        )
        spouse = person.marital_unit.any(grandparent) & ~person.spm_unit.any(
            parent & ~person("is_child", year)
        )
        # 468 NAC 2-009.06 attributes an undocumented parent's income.
        excluded_relative = (
            ~person("is_citizen_or_legal_immigrant", year)
            & ~receives_ssi
            & nonparent_grandparent(person, period)
        )
        income = where((receives_ssi & ~spouse) | excluded_relative, 0, income)
    if period.start >= (2015, 1, 1):
        income = where(outside_unborn_unit(person, period, parameters), 0, income)
    return spm_unit.sum(income)
