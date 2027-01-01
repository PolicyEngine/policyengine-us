from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.ala.ga._case import (
    case_total,
    spouse_in_case,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def monthly_cash(person, period, sources):
    """A loss at one source cannot offset cash from another."""
    total = np.zeros(person.count)
    for source in sources:
        total = total + max_(person(source, period), 0)
    return total


def in_work_program(person, period):
    """Carry each person's last entry forward, as for a person alone.

    One person's entry for a month stores false for everybody else.
    """
    first, *later = period.this_year.get_subperiods(MONTH)[: period.start.month]
    value = person("is_in_work_program", first)
    for month in later:
        entered = reported(person, "is_in_work_program", month)
        value = where(entered, person("is_in_work_program", month), value)
    return value


def studies_full_time(person, period):
    year = period.this_year
    # A reported disability need not have an SSI disability determination.
    exempt = (
        person("is_ssi_aged_blind_disabled", year)
        | person("is_disabled", year)
        | in_work_program(person, period)
    )
    return person("is_full_time_college_student", year) & ~exempt


def case_ceiling(person, period, claims, income, single, couple, available):
    """Count couples once and assess other adults separately.

    Each person's available income is what they contribute if only their
    spouse claims. Read it on the claimant's row only for a resident spouse.
    """
    spouse = spouse_in_case(person, period)
    both = claims & where(spouse >= 0, claims[spouse], False)
    spouse_income = where(spouse >= 0, available[spouse], 0)
    alone = max_(single - income - spouse_income, 0)
    together = max_(couple - case_total(person, period, income), 0) / 2
    return person.spm_unit.reference_entity.sum(claims * where(both, together, alone))
