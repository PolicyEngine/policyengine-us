from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
)


class tx_tanf_farm_profit(Variable):
    value_type = float
    entity = Person
    label = "Texas TANF farm profit of a parent or a parent's spouse"
    unit = USD
    documentation = (
        "Positive farm income of parents and their spouses who do not receive SSI. "
        "Gross farm receipts are unavailable to determine deductible losses."
    )
    definition_period = YEAR
    defined_for = StateCode.TX
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-401",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-403",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-404",
    )

    def formula(person, period, parameters):
        child = person("is_child", period)
        excluded = child | person("is_grandparent_raising_grandchild", period)
        # Only infer parenthood from a return for children without parent IDs.
        unlinked_child = person.tax_unit.any(child & ~has_parent_ids(person, period))
        parent = ~excluded & (
            (linked_child_count(person, period, child) > 0)
            | (person("own_children_in_household", period) > 0)
            | (person("is_tax_unit_head_or_spouse", period) & unlinked_child)
        )
        counted = parent | (~excluded & person.marital_unit.any(parent))
        on_ssi = (add(person, period, ["ssi"]) > 0) | (
            add(person, period, ["receives_ssi"]) > 0
        )
        profit = max_(person("farm_operations_income", period), 0)
        return where(counted & ~on_ssi, profit, 0)
