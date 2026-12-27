from policyengine_us.model_api import *


class ia_fip_available_real_estate_equity(Variable):
    value_type = float
    entity = Person
    label = "Available nonhomestead real estate equity for Iowa FIP"
    documentation = (
        "For a person whose resources Iowa counts, including a parent in the unit "
        "whose own needs are left out of the grant, enter their share of equity "
        "in nonhomestead property they own and "
        "control for the month, after legal debts, claims, and liens against each "
        "property. Floor each property's equity at zero. Use equal shares for "
        "jointly owned property unless other shares are established. Include equity "
        "that qualifies for an exemption and report that portion separately."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    reference = "https://www.legis.iowa.gov/docs/iac/rule/441.41.26.pdf#page=2"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve cents when subtracting large exempt balances.
        self.dtype = np.dtype(np.float64)

    def formula(person, period, parameters):
        return person.filled_array(0)
