from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.la.general_relief.eligibility.la_general_relief_spouse_case import (
    CASES_START,
    receives_other_cash_aid,
    spouse_members,
    SCHEDULE_START,
)


def dollars(value):
    # Recover source cents before summing float32 inputs in double precision.
    return np.round(value.astype(np.float64), 2)


def yearly_cash(person, year, sources):
    income = np.zeros(person.count)
    for source in sources:
        amount = dollars(person(source, year))
        # GR 44-101: expenses can exhaust a source, but a loss cannot
        # reduce the cash available from another source.
        income += max_(amount, 0) if year.start.date >= CASES_START else amount
    return income


def annual_income(person, period, parameters, leave_out=("ssi", "tanf")):
    sources = parameters(period).gov.local.ca.la.general_relief.income_sources
    return yearly_cash(person, period, (s for s in sources if s not in leave_out))


def income_members(spm_unit, month):
    if month.start.date < SCHEDULE_START:
        members = np.ones(spm_unit.members.count, dtype=bool)
        return members, ~members
    _, pair, eligible = spouse_members(spm_unit, month)
    # If neither spouse can be aided, everybody's income counts.
    identified = spm_unit.project(spm_unit.any(pair & eligible))
    person = spm_unit.members
    aided = receives_other_cash_aid(person, month)
    included = ~identified | (pair & ~aided)
    responsible = pair & ~eligible & ~aided & identified
    return included, responsible


class la_general_relief_gross_income(Variable):
    value_type = float
    # SPM unit level so that the person-level sources are summed over members
    # and SPM-unit-level sources (tanf) are counted once, not once per member.
    entity = SPMUnit
    unit = USD
    label = (
        "Gross Income sources accounted for under the Los Angeles County General Relief"
    )
    definition_period = YEAR
    defined_for = "in_la"
    reference = "https://drive.google.com/file/d/1Oc7UuRFxJj-eDwTeox92PtmRVGnG9RjW/view?usp=sharing"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        annual = annual_income(person, period, parameters)
        total = dollars(spm_unit("tanf", period))
        for month in period.get_subperiods(MONTH):
            included, _ = income_members(spm_unit, month)
            monthly = annual / 12 + dollars(person("ssi", month))
            total += spm_unit.sum(included * monthly)
        return total
