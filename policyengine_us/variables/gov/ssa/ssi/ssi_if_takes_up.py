from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._federal_ssi_payment import (
    has_federally_administered_supplement,
    positive_federal_ssi,
)


class ssi_if_takes_up(Variable):
    value_type = float
    entity = Person
    label = "SSI if takes up"
    documentation = (
        "Supplemental Security Income the person would receive if they "
        "take up the program, regardless of reported take-up. The $1 minimum "
        "uses the recipient's federally administered state award where modeled. "
        "For earlier periods the model applies the minimum where it has "
        "verified standalone payment coverage."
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

        payment = positive_federal_ssi(person, period)
        rounding = p.ssi_payment_rounding
        mills_per_dollar = getattr(rounding, "calculation_units_per_dollar", None)
        rounded = payment
        if mills_per_dollar is not None:
            cents_per_dollar = rounding.payment_units_per_dollar
            mills_per_cent = mills_per_dollar / cents_per_dollar
            mills = np.floor(payment * mills_per_dollar)
            # Multiplication can land on the wrong side of a mill.
            # Check the mill boundaries in the original dollar units.
            mills += payment >= (mills + 1) / mills_per_dollar
            mills -= payment < mills / mills_per_dollar
            rounded = np.ceil(mills / mills_per_cent) / cents_per_dollar

        minimum = getattr(p, "ssi_minimum_payment", None)
        if minimum is None:
            return rounded
        needs_minimum = (payment > 0) & (rounded < minimum)
        if not np.any(needs_minimum):
            return rounded

        has_supplement = has_federally_administered_supplement(
            person, period, parameters, needs_minimum, rounded
        )
        return where(needs_minimum & ~has_supplement, minimum, rounded)
