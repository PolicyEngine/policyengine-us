from policyengine_us.model_api import *


class is_child_dependent(Variable):
    value_type = bool
    entity = Person
    label = "Is a child dependent based on the IRS definition"
    documentation = """
    Includes qualifying children and older children who qualify as
    dependents under IRC 152(d). Parents, grandparents and unrelated
    household members can be qualifying relatives without being children.
    """
    reference = [
        "https://uscode.house.gov/us/usc/t26/s152/#c-3-A",
        "https://uscode.house.gov/us/usc/t26/s152/#c-3-B",
        "https://uscode.house.gov/us/usc/t26/s152/#d",
    ]
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"

    def formula(person, period, parameters):
        qualifying_child = person("is_irs_qualifying_child", period)
        qualifying_relative = person("is_qualifying_relative_dependent", period)
        ancestor = person("is_parent_or_grandparent_of_filer_or_spouse", period)
        related = person("is_related_to_head_or_spouse", period)
        return qualifying_child | (qualifying_relative & related & ~ancestor)
