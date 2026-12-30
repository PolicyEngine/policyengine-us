from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.ala.ga._case import (
    case_total,
    spouse_in_case,
)


def monthly_cash(person, period, sources):
    """A loss at one source cannot offset cash from another."""
    total = np.zeros(person.count)
    for source in sources:
        total = total + max_(person(source, period), 0)
    return total


def studies_full_time(person, period):
    year = period.this_year
    # A reported disability need not have an SSI disability determination.
    exempt = (
        person("is_ssi_aged_blind_disabled", year)
        | person("is_disabled", year)
        | person("is_in_work_program", period)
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
