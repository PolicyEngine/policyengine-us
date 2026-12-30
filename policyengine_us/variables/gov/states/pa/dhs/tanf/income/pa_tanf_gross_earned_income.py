from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.pa.dhs.tanf.income.pa_tanf_gross_unearned_income import (
    total_or_parts,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class pa_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania TANF gross earned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.PA
    reference = "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter183/chap183toc.html"

    def formula(person, period, parameters):
        total = person("tanf_gross_earned_income", period)
        # 55 Pa. Code 183.22 counts profit. Assume the owner works in
        # the business so the earned income deductions are available.
        profit = max_(
            0,
            total_or_parts(
                person,
                period,
                "partnership_s_corp_income",
                ["partnership_income", "s_corp_income"],
            ),
        )
        year = period.this_year
        child = person("is_child", year)
        # A child on either spouse's return, a child count or a parent ID
        # connects the farmer to the children in the case.
        parent = (
            person.marital_unit.any(person.tax_unit.any(child))
            | (person("own_children_in_household", year) > 0)
            | (linked_child_count(person, year) > 0)
        )
        in_case = ~child & (parent | ~person.spm_unit.any(child))
        # 55 Pa. Code 183.22 includes operating a farm. A loss cannot
        # reduce wages or profit from another business.
        farm = where(in_case, max_(0, person("farm_operations_income", period)), 0)
        entered = reported(person, "tanf_gross_earned_income", period)
        return total + where(entered, 0, profit + farm)
