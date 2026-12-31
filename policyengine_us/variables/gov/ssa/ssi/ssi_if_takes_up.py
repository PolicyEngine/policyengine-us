from policyengine_us.model_api import *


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
    reference = "https://www.law.cornell.edu/uscode/text/42/1382"

    def formula(person, period, parameters):
        if parameters(period).gov.ssa.ssi.abolish_ssi:
            return 0

        # Apply floor: SSI cannot be negative. Under spousal deeming,
        # uncapped_ssi already applies 20 CFR 416.1163(e)(2), which also keeps
        # the benefit at or below the individual Federal benefit rate.
        payment = max_(0, person("uncapped_ssi", period))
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
