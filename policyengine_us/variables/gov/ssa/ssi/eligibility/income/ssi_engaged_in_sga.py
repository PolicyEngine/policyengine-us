from decimal import Decimal

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_earnings_precision import (
    exact_dollar_amounts,
    exact_earned_sources,
    wage_limited_pretax_premiums,
)


class ssi_engaged_in_sga(Variable):
    value_type = bool
    entity = Person
    label = "SSI work earnings exceed the SGA limit"
    definition_period = YEAR
    reference = (
        "https://www.ssa.gov/OP_Home/cfr20/416/416-0971.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0410505010",
        "https://secure.ssa.gov/poms.nsf/lnx/0410505015",
        "https://secure.ssa.gov/poms.nsf/lnx/0410510012",
    )
    documentation = (
        "Whether non-blind work earnings exceed the SGA limit. Work earnings "
        "are wages plus the net of the business earned-income sources, "
        "floored at zero: losses net across businesses but never reduce "
        "wages. Payroll health insurance premiums remain in these earnings, "
        "including pretax salary reductions excluded from SSI payment income."
    )

    def formula(person, period, parameters):
        # SGA does not apply to blind individuals
        is_blind = person("is_blind", period)

        return earnings_exceed_ssi_sga(person, period, parameters) & ~is_blind


def earnings_exceed_ssi_sga(person, period, parameters):
    """Apply the earnings test apart from the SSI blindness exemption."""
    sources = parameters(period).gov.ssa.ssi.income.sources
    income = annual_input(person, period, "ssi_earned_income")
    if income is None:
        # Read wage components before aggregation and keep business losses
        # from reducing gross wages at the SGA threshold.
        business_sources = [
            name for name in sources.self_employment if name in sources.earned
        ]
        nonbusiness_sources = [
            name for name in sources.earned if name not in sources.self_employment
        ]
        income = exact_earned_sources(person, period, nonbusiness_sources) + max_(
            exact_earned_sources(person, period, business_sources), 0
        )
    else:
        income = exact_dollar_amounts(np.broadcast_to(income, (person.count,)))
        if "employment_income" in sources.earned:
            # DI 10505.010 A includes payroll premiums in SGA wages.
            income = income + wage_limited_pretax_premiums(person, period)

    monthly_limit = parameters(period).gov.ssa.sga.non_blind
    annual_limit = Decimal(str(monthly_limit)) * MONTHS_IN_YEAR
    return income > annual_limit
