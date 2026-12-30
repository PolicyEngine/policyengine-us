from policyengine_us.model_api import *


class medicaid_kinship_foster_child(Variable):
    value_type = bool
    entity = Person
    label = "Foster child in the care of a qualifying Medicaid relative"
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-42/section-435.4"
    documentation = "Report on the child when the claiming caretaker lives with the child, has primary responsibility and meets the caretaker-relative relationship test by blood, adoption or marriage. A foster placement alone does not establish the relationship. With just one dependent, use a reported grandparent raising their grandchild. For multiple dependents report the relationship separately for each child."

    def formula(person, period, parameters):
        grandparent = person("is_grandparent_raising_grandchild", period)
        dependent = person("is_tax_unit_dependent", period)
        return (
            dependent
            & (person.tax_unit.sum(dependent) == 1)
            & person.tax_unit.any(grandparent & ~dependent)
        )
