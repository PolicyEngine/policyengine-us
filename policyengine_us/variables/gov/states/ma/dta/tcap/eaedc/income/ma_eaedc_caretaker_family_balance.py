from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    earned_income_parts,
    unearned_and_deemed_income,
)
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc.income.ma_eaedc_income_test_balance import (
    _cent_rounded_balance,
)
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc.income.ma_eaedc_standard_assistance import (
    standard_from_increments,
    standard_from_published_rows,
    unit_size,
)


def _family_balance(spm_unit, period, parameters, one_unit_standard):
    person = spm_unit.members
    family = person("ma_eaedc_caretaker_family_member", period)
    report = person("ma_eaedc_reported_assistance_unit_membership", period)
    reports = report.possible_values
    # A report puts someone in the family's unit or leaves them out of it.
    member = person.spm_unit.any(family) & where(
        report == reports.UNSPECIFIED, family, report == reports.INCLUDED
    )
    size = unit_size(spm_unit, period, member)
    standard = one_unit_standard(spm_unit, period, parameters, size)

    def total(amount):
        return spm_unit.sum(where(member, amount, 0))

    earnings, deductible_earnings, care = earned_income_parts(
        person, period, parameters
    )
    earned = total(earnings) - min_(total(care), total(deductible_earnings))
    other_income = total(unearned_and_deemed_income(person, period, parameters, member))
    return _cent_rounded_balance(standard, earned + other_income)


class ma_eaedc_caretaker_family_balance(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC standard less income for the caretaker family"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "The grant of the household's caretaker family if the family applies. "
        "Below zero, the family fails the income test. Zero without a "
        "caretaker family."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-310",  # (A)(5)
        "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/olg%20docs/regulations/tcap/704.pdf#page=61",
    )

    def formula(spm_unit, period, parameters):
        return _family_balance(spm_unit, period, parameters, standard_from_increments)

    def formula_2025_04_01(spm_unit, period, parameters):
        return _family_balance(
            spm_unit, period, parameters, standard_from_published_rows
        )
