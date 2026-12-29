from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.slspc.aca_ptc_slcsp import benchmark_premium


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
    assuming a place in the program. The model uses the second-lowest-cost
    silver plan as a premium proxy. Starting in 2027 each enrollee pays
    a monthly contribution.
    """

    def formula(tax_unit, period, parameters):
        return tax_unit("slcsp", period, options=[ADD])

    def formula_2023(tax_unit, period, parameters):
        eligible = tax_unit.members("co_omnisalud_eligible", period)
        enrollees = tax_unit.sum(eligible)
        subsidy = np.zeros(tax_unit.count)
        for month in period.get_subperiods(MONTH):
            p = parameters(month).gov.states.co.hcpf.omnisalud
            # Core fills omitted returns with zero in a supplied array.
            # A calculated federal price may cover different people.
            premium = np.zeros(tax_unit.count)
            if has_input_for_period(tax_unit.simulation, "slcsp", month):
                premium = tax_unit("slcsp", month)
            if (premium <= 0).any():
                quote = benchmark_premium(
                    tax_unit, month, parameters, eligible, eligible
                )
                premium = where(premium > 0, premium, quote)
            subsidy += max_(premium - enrollees * p.monthly_contribution, 0)
        return subsidy
