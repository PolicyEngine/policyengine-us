from policyengine_us.model_api import *


class StateAndLocalTaxElection(Enum):
    NOT_REPORTED = "Not reported"
    INCOME_TAX = "State and local income taxes"
    SALES_TAX = "State and local general sales taxes"


class state_and_local_tax_election(Variable):
    value_type = Enum
    possible_values = StateAndLocalTaxElection
    default_value = StateAndLocalTaxElection.NOT_REPORTED
    entity = TaxUnit
    label = "Federal Schedule A election between income and sales taxes"
    documentation = (
        "Whether the filer deducts state and local income taxes or general "
        "sales taxes on federal Schedule A line 5a. When the election is not "
        "reported, the model deducts the larger amount. Each tax year takes "
        "its own election. After setting it on a root simulation that already "
        "calculated line 5a, call drop_computed_arrays before calculating "
        "line 5a or an output that depends on it again."
    )
    definition_period = YEAR
    reference = "https://www.irs.gov/pub/irs-prior/i1040sca--2024.pdf#page=3"

    def formula(tax_unit, period, parameters):
        # A formula keeps an election from carrying into the next tax year.
        return np.full(tax_unit.count, StateAndLocalTaxElection.NOT_REPORTED)
