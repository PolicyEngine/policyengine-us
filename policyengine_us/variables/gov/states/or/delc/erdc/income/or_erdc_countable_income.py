from policyengine_us.model_api import *
from importlib import import_module
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)

earned_income = import_module(
    "policyengine_us.variables.gov.states.or.delc.erdc.income.or_erdc_countable_earned_income"
)


def annual_countable_cents(spm_unit, period, income):
    """Rebuild the selected application's total before monthly float storage."""
    person = spm_unit.members
    member = person("or_erdc_filing_group_member", period)
    total = np.zeros(person.count)
    for source in income.sources:
        if source == "or_erdc_countable_earned_income":
            amount, _ = earned_income.annual_earnings(
                person, period, income.earned_sources
            )
            amount *= earned_income.counted_workers(person, period)
        elif source == "ssi":
            # SSI is a monthly benefit. The remaining sources are annual.
            total += earned_income.cents(person(source, period)) * MONTHS_IN_YEAR
            continue
        else:
            amount = earned_income.cents(person(source, period.this_year))
        entered = reported(person, source, period)
        if entered.any():
            amount = where(
                entered,
                earned_income.cents(person(source, period)) * MONTHS_IN_YEAR,
                amount,
            )
        total += amount
    result = spm_unit.sum(member * total)
    name = "or_erdc_countable_income"
    entered = reported(spm_unit, name, period)
    if entered.any():
        return where(
            entered,
            earned_income.cents(spm_unit(name, period)) * MONTHS_IN_YEAR,
            result,
        )
    return result


class or_erdc_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "Oregon ERDC countable income"
    documentation = (
        "Covers the first application in the SPM unit only. When several "
        "families apply, or_erdc adds the payments of all of them."
    )
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0035"
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        p = parameters(period).gov.states["or"].delc.erdc.income.countable_income
        member = person("or_erdc_filing_group_member", period)
        return spm_unit.sum(member * add(person, period, p.sources))
