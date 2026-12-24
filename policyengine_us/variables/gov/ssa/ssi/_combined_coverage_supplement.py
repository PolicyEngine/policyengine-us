"""SSI amounts a state supplement reads for a child on the combined-coverage rate.

SSA pays a child who is limited to $30 only because of private insurance the
state supplement "that would apply to them if they were not subject to the
$30 payment limit" (POMS SI 00520.011 C.6 and F.4). These functions return the
usual SSI amounts for everyone else.
"""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)


def _combined_coverage(person, period):
    return person("ssi_medical_facility_rate_due_to_combined_coverage", period)


def supplement_ssi_rate(person, period, parameters):
    """The federal rate, before the $30 limit for combined coverage."""
    rate = person("ssi_amount_if_eligible", period)
    combined = _combined_coverage(person, period)
    if not combined.any():
        return rate
    # These children are under 18 and unmarried, so the individual rate applies.
    p = parameters(period).gov.ssa.ssi.amount
    arrangement = person("ssi_state_supplement_living_arrangement", period)
    another = arrangement == SSIFederalLivingArrangement.ANOTHER_PERSONS_HOUSEHOLD
    unlimited = p.individual * where(another, 1 - p.one_third_reduction_rate, 1)
    return where(combined, unlimited, rate)


def supplement_uncapped_ssi(person, period, parameters):
    """The federal rate less countable income, before the $30 limit."""
    uncapped = person("uncapped_ssi", period)
    combined = _combined_coverage(person, period)
    if not combined.any():
        return uncapped
    unlimited = person("is_ssi_eligible", period) * (
        supplement_ssi_rate(person, period, parameters)
        - person("ssi_countable_income_monthly", period)
    )
    return where(combined, unlimited, uncapped)


def supplement_ssi(person, period, parameters):
    """The federal payment, before the $30 limit."""
    ssi = person("ssi", period)
    combined = _combined_coverage(person, period)
    if not combined.any() or parameters(period).gov.ssa.ssi.abolish_ssi:
        return ssi
    unlimited = max_(0, supplement_uncapped_ssi(person, period, parameters))
    takes_up = person("takes_up_ssi_if_eligible", period.this_year)
    return where(combined, unlimited * takes_up, ssi)
