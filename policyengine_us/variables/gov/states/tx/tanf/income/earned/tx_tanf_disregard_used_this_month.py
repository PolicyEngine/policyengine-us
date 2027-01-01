from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
    reported,
)


def own_latest_entry(person, name, period):
    """Each person's own entry for the month, or their latest of the year before.

    Once anybody has an entry for a month, Core stores the default for everybody
    without one. This would hide what they entered for an earlier month or for
    the whole year.
    """
    value = person(name, period)
    known = np.zeros(person.count, dtype=bool)
    for months_ago in range(MONTHS_IN_YEAR):
        entries = entered_values(person, name, period.offset(-months_ago))
        if entries is None:
            # Flat inputs cover everybody.
            return value
        own = np.array([entry is not None for entry in entries]) & ~known
        amounts = np.array([entry or 0 for entry in entries]).astype(value.dtype)
        value = where(own, amounts, value)
        known |= own
    return value


class tx_tanf_disregard_used_this_month(Variable):
    value_type = bool
    entity = Person
    label = "Reported count shows a paid month with the Texas TANF 90% deduction"
    definition_period = MONTH
    defined_for = StateCode.TX
    documentation = (
        "True if this worker's tx_tanf_disregard_months_used is entered for "
        "this month and the next, and is exactly one higher next month. For "
        "December enter the count for the next January too."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-409",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1420-types-deductions",
    )

    # The handbook's text on the paid uses dates from October 2015. Before that
    # month the needs test doesn't yet know a deduction that is used up.
    def formula_2015_10_01(person, period, parameters):
        name = "tx_tanf_disregard_months_used"
        following = period.offset(1)
        # Each worker's own two entries. Somebody else's entry, or a count
        # that the engine carries on to a blank month, shows nothing.
        counted = reported(person, name, period) & reported(person, name, following)
        if not counted.any():
            return counted
        p = parameters(period).gov.states.tx.tanf.income.disregards
        used = person(name, period)
        later = person(name, following)
        barred = own_latest_entry(person, "tx_tanf_disregard_unavailable", period)
        return (
            counted
            & ~barred
            & (later == used + 1)
            & (later <= p.continuing_recipient_months)
        )
