from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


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

    def formula_2009_09_01(person, period, parameters):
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
        barred = person("tx_tanf_disregard_unavailable", period)
        return (
            counted
            & ~barred
            & (later == used + 1)
            & (later <= p.continuing_recipient_months)
        )
