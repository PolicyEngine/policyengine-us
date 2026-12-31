from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.slspc.aca_ptc_slcsp import benchmark_premium


def age_factors(tax_unit, period, parameters, group):
    """Sum the premium age factors of a group on the return. Like
    benchmark_premium, it counts at most three children."""
    person = tax_unit.members
    p = parameters(period).gov.aca
    age = person("age", period.this_year)
    child = group & (age <= p.slcsp.max_child_age)
    rank = person.get_rank(tax_unit, -age, condition=child)
    charged = group & (~child | (rank < p.max_child_count))
    return tax_unit.sum(charged * person("slcsp_age_curve_multiplier", period))


class co_omnisalud(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado OmniSalud premium subsidy"
    unit = USD
    definition_period = YEAR
    defined_for = "co_omnisalud_tax_unit_eligible"
    reference = [
        "https://connectforhealthco.com/new-customers/omnisalud/",
        "https://connectforhealthco.com/get-started/omnisalud/",
        "https://coloradoimmigrant.org/wp-content/uploads/2024/03/Eng.-OmniSalud-Guide-2024.pdf",
    ]
    documentation = """
    Colorado OmniSalud provides a premium subsidy (SilverEnhanced Savings)
    to people with a place in the program. A place is assumed for undocumented
    adults, visa holders and work-authorized asylum applicants, and must be
    entered for the other lawful statuses that lose the federal premium credit.
    The model uses the second-lowest-cost silver plan as a premium proxy. An
    entered premium is the price for the Marketplace enrollees on the return.
    If another member is one, the eligible members' price follows from it by
    age. Starting in 2027 each enrollee pays a monthly contribution.
    """

    def formula(tax_unit, period, parameters):
        return tax_unit("slcsp", period, options=[ADD])

    def formula_2023(tax_unit, period, parameters):
        eligible = tax_unit.members("co_omnisalud_eligible", period)
        enrollees = tax_unit.sum(eligible)
        marketplace = tax_unit.members("is_aca_marketplace_enrollee", period)
        other_coverage = tax_unit.any(marketplace & ~eligible)
        subsidy = np.zeros(tax_unit.count)
        for month in period.get_subperiods(MONTH):
            p = parameters(month).gov.states.co.hcpf.omnisalud
            # Core fills omitted returns with zero in a supplied array.
            # A calculated federal price may cover different people.
            premium = np.zeros(tax_unit.count)
            if has_input_for_period(tax_unit.simulation, "slcsp", month):
                premium = tax_unit("slcsp", month)
            if other_coverage.any():
                # The entered price is for the Marketplace enrollees. For one
                # plan and area, prices differ by age (45 CFR 147.102(a)).
                own = age_factors(tax_unit, month, parameters, eligible)
                policy = age_factors(tax_unit, month, parameters, marketplace)
                own_price = premium * own / where(policy > 0, policy, 1)
                premium = where(other_coverage, own_price, premium)
            missing = premium <= 0
            if missing.any():
                quote = benchmark_premium(
                    tax_unit, month, parameters, eligible, eligible
                )
                premium = where(missing, quote, premium)
            subsidy += max_(premium - enrollees * p.monthly_contribution, 0)
        return subsidy
