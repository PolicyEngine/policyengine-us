from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_any,
)


class il_ccap_countable_military_retirement_pay(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Illinois CCAP countable military retired pay"
    defined_for = StateCode.IL
    reference = (
        # IDHS CCAP Policies 01.02.02(5) and 01.02.03(27).
        "https://www.dhs.state.il.us/page.aspx?item=10163",
        "https://www.dhs.state.il.us/page.aspx?item=10160",
    )

    def formula(person, period, parameters):
        eligible_child = person("il_ccap_eligible_child", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        responsible = head_or_spouse & person.tax_unit.any(eligible_child)
        parent = is_parent_of_any(person, period.this_year, eligible_child)
        pay = person("military_retirement_pay", period)
        return where(responsible | parent, pay, 0)
