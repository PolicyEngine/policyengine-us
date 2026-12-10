from policyengine_us.model_api import *


class mi_fip_attends_qualifying_school(Variable):
    value_type = bool
    entity = Person
    label = (
        "Attends a qualifying school for the Michigan FIP student earnings exclusion"
    )
    documentation = (
        "Covers elementary, middle and high school, homeschooling and GED classes. "
        "Includes school breaks with plans to return and the month qualifying attendance ends."
    )
    definition_period = MONTH
    defined_for = StateCode.MI
    # PDF pages 2-3
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/501.pdf#page=2"
    )

    def formula(person, period, parameters):
        year = period.this_year
        in_k12 = person("is_in_k12_school", year)
        return in_k12 & has_input_for_period(
            person.simulation, "is_in_k12_school", year
        )
