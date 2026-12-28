from policyengine_us.model_api import *


class ia_fip_exempt_real_estate_equity(Variable):
    value_type = float
    entity = Person
    label = "Exempt portion of available real estate equity for Iowa FIP"
    documentation = (
        "Enter the portion of the person's available nonhomestead real estate equity "
        "that qualifies for an exemption in the month. This can include life estates, "
        "property that produces income consistent with fair market value, property "
        "publicly advertised for sale at a price consistent with fair market value, "
        "and the exempt share of capital assets of a self-employed household. Apply "
        "the exemptions and limits in effect for the month before entering the amount."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    reference = "https://www.legis.iowa.gov/docs/iac/rule/441.41.26.pdf"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve cents when subtracting large exempt balances.
        self.dtype = np.dtype(np.float64)

    def formula(person, period, parameters):
        return person.filled_array(0)
