from policyengine_us.model_api import *


class mi_homestead_taxable_value(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Michigan homestead taxable value"
    documentation = (
        "Enter only this owner's share of the homestead's taxable value each "
        "year, excluding qualifying unoccupied agricultural land. After a "
        "purchase, another ownership change or new construction, enter the "
        "new value because it may be higher. If nobody in the run enters a "
        "value for the year, the model increases this person's earlier entry "
        "by Michigan's inflation multiplier for capped value, limited to "
        "5% growth per year. If someone else enters "
        "a value for the year, this person's missing entry stays blank even "
        "with an earlier entry. For a blank or no entry at all, the credit "
        "uses this person's assessed property value. An assessment entered "
        "only for an earlier year doesn't count. For example, entering "
        "the entire home's $150,000 for one spouse when each has an assessed "
        "share of $80,000 gives $230,000 and no 2025 credit instead of up "
        "to $1,900."
    )
    unit = USD
    quantity_type = STOCK
    uprating = (
        "gov.states.mi.tax.income.credits.homestead_property_tax.taxable_value_index"
    )
    definition_period = YEAR
    defined_for = StateCode.MI
    default_value = -1  # Zero is a reported taxable value.
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-520",
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-211-27a",
    )
