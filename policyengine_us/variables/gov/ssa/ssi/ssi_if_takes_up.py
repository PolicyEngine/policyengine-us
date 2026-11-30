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
    reference = (
        "https://www.ssa.gov/OP_Home/ssact/title16b/1611.htm",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-0503.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0502001005",
        "https://secure.ssa.gov/poms.nsf/lnx/0502001010",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.ssa.ssi
        if p.abolish_ssi:
            return 0

        # Apply floor: SSI cannot be negative. Under spousal deeming,
        # uncapped_ssi already applies 20 CFR 416.1163(e)(2), which also keeps
        # the benefit at or below the individual Federal benefit rate.
        payment = max_(0, person("uncapped_ssi", period))

        rounding = p.ssi_payment_rounding
        mills_per_dollar = getattr(rounding, "calculation_units_per_dollar", None)
        if mills_per_dollar is None:
            return payment

        cents_per_dollar = rounding.payment_units_per_dollar
        mills_per_cent = mills_per_dollar / cents_per_dollar
        mills = np.floor(payment * mills_per_dollar)
        rounded = np.ceil(mills / mills_per_cent) / cents_per_dollar

        # A federally administered supplement counts toward the same minimum.
        # Apply the standalone minimum where the schedule rules out a supplement.
        supplement_states = getattr(p, "federally_administered_state_supplements", None)
        if supplement_states is None:
            return rounded

        state = person.household("state_code_str", period.this_year)
        is_standalone = ~np.isin(state, supplement_states)
        return where(
            (payment > 0) & is_standalone,
            max_(rounded, p.ssi_minimum_payment),
            rounded,
        )
