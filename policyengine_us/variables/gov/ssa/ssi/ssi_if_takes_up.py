from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_age_attainment_month,
)


class ssi_if_takes_up(Variable):
    value_type = float
    entity = Person
    label = "SSI if takes up"
    documentation = (
        "Supplemental Security Income the person would receive if they "
        "take up the program, regardless of reported take-up."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1382#c_7",
        "https://www.ecfr.gov/current/title-20/section-416.501",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.ssa.ssi
        if p.abolish_ssi:
            return 0

        # Apply floor: SSI cannot be negative. Under spousal deeming,
        # uncapped_ssi already applies 20 CFR 416.1163(e)(2), which also keeps
        # the benefit at or below the individual Federal benefit rate.
        amount = max_(0, person("uncapped_ssi", period))
        if p.payment_starts_month_after_eligibility:
            # Keep uncapped_ssi available for programs that test income.
            attainment = ssi_age_attainment_month(person, period, parameters)
            return where(period.start.month == attainment, 0, amount)
        return amount
