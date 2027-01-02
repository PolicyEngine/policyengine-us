from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class mo_ccs_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Missouri Child Care Subsidy countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.MO
    reference = "https://www.law.cornell.edu/regulations/missouri/5-CSR-25-200-050"

    def formula(spm_unit, period, parameters):
        return gross_cents(spm_unit, period, parameters) / (100 * MONTHS_IN_YEAR)


def gross_cents(spm_unit, period, parameters):
    """Annual gross cents for both monthly income and the sliding fee chart."""
    person = spm_unit.members
    year = period.this_year
    sources = parameters(period).gov.states.mo.dese.ccs.income.countable_income.sources
    # Manual § 5.6.3(2), May 2026. Age alone can set both calculated flags.
    exempt = np.zeros(person.count, dtype=bool)
    if period.start >= (2026, 5, 1):
        attending = (
            (
                reported(person, "is_in_k12_school", year)
                & person("is_in_k12_school", year)
            )
            | person("is_in_secondary_school", year)
            | (
                reported(person, "is_full_time_student", year)
                & person("is_full_time_student", year)
            )
            | person("is_full_time_college_student", year)
            | person("is_part_time_college_student", year)
        )
        exempt = (person("age", year) < 18) & attending

    total = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        cents = np.rint(person(source, year).astype(np.float64) * 100)
        if source in (
            "employment_income",
            "self_employment_income",
            "farm_operations_income",
        ):
            cents = where(exempt, 0, cents)
        total += cents
    return spm_unit.sum(total)
