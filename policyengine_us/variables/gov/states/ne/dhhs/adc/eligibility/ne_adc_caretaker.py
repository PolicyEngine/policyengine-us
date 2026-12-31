from policyengine_us.model_api import *


class ne_adc_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Nebraska ADC parent or presumed caretaker"
    definition_period = YEAR
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_468.pdf/223"
    defined_for = StateCode.NE

    def formula(person, period, parameters):
        # Without parent links, retain adult heads and spouses. Age alone
        # cannot distinguish a second parent from a grown child.
        linked_child = (person("co_resident_parent_1_index", period) >= 0) | (
            person("co_resident_parent_2_index", period) >= 0
        )
        presumed = person("is_tax_unit_head_or_spouse", period) & ~person(
            "is_child", period
        )
        return person("is_parent", period) | (presumed & ~linked_child)
