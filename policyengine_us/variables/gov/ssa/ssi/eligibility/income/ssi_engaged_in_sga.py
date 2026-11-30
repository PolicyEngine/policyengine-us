from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_earned_income import (
    ssi_nese_deduction,
    ssi_self_employment_net,
)


class ssi_engaged_in_sga(Variable):
    value_type = bool
    entity = Person
    label = "Income less than the SGA limit"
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
        sources = parameters(period).gov.ssa.ssi.income.sources
        income = person("ssi_earned_income", period)
        if annual_input(person, period, "ssi_earned_income") is None:
            # Use the gross work-earnings proxy and keep net losses out of wages.
            income = (
                income
                + ssi_nese_deduction(person, period, parameters)
                + max_(-ssi_self_employment_net(person, period, sources), 0)
            )
        # POMS DI 10505.010A counts payroll insurance premiums for SGA.
        # Restore exactly the wage-limited premium exclusion made by
        # ssi_earned_income, preserving the prior gross work-earnings base.
        # With ssi_earned_income computed, income is wages plus the business
        # net floored at zero.
        if "employment_income" in sources.earned:
            wages = max_(person("employment_income", period), 0)
            pretax_premiums = max_(
                person("pre_tax_health_insurance_premiums", period), 0
            )
            income = income + min_(wages, pretax_premiums)
        monthly_income = income / MONTHS_IN_YEAR
        p = parameters(period).gov.ssa.sga

        # SGA does not apply to blind individuals
        is_blind = person("is_blind", period)

        return (monthly_income > p.non_blind) & ~is_blind
