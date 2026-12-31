from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_payment_deferred,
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
        # Keep uncapped_ssi available for programs that test income.
        payment = where(ssi_payment_deferred(person, period, parameters), 0, amount)
        ssi = parameters.gov.ssa.ssi
        states = ssi.state_supplement.federally_administered_states(period.start)
        if states is None:
            return payment

        # Income exactly at the limit can leave a stored remainder below a
        # tenth of a cent. That isn't a payment.
        minimum = ssi.minimum_payment(period.start)
        below_minimum = (np.round(payment, 4) >= 0.001) & (payment < minimum)
        if not np.any(below_minimum):
            return payment

        # SI 02001.005 A.2 and B.2 apply to each member's combined check.
        # NOTE: Supplements can depend on SSI itself. Keep the existing
        # payment where SSA may also pay a supplement, to avoid applying
        # the minimum twice or introducing a circular dependency.
        state = person.household("state_code_str", period.this_year)
        federal_only = ~np.isin(state, states)
        return where(federal_only & below_minimum, minimum, payment)
