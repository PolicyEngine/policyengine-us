from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    is_parent_of_any,
    linked_child_count,
    possible_parent,
)
from policyengine_us.variables.gov.states.ms.dhs.ccpp.ms_ccpp_countable_earned_income import (
    sum_monthly_income,
)


class ms_ccpp_countable_military_retirement_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Mississippi CCPP countable military retirement income"
    defined_for = StateCode.MS
    reference = (
        # Rule 5.5, PDF pages 24-25
        "https://www.mdhs.ms.gov/wp-content/uploads/2023/09/deccd-child-policy-manual-2021-1.pdf#page=24",
        # Rule 5.4, PDF pages 28-29
        "https://www.sos.ms.gov/adminsearch/ACCode/00000340c.pdf#page=28",
    )

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve annual cents through monthly proration.
        self.dtype = np.dtype(np.float64)

    def formula(person, period, parameters):
        eligible_child = person("ms_ccpp_eligible_child", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        first, second = co_resident_parent_indices(person, period)
        no_resident_parent = (first < 0) & (second < 0)
        # A named parent filing on the child's return also brings in
        # their spouse. A dependent parent does not bring in the filers.
        unit = person.tax_unit.reference_entity.members_entity_id
        parent_files = (
            (first >= 0) & (unit[first] == unit) & head_or_spouse[first]
        ) | ((second >= 0) & (unit[second] == unit) & head_or_spouse[second])
        # Ids can leave out the child's other parent. A child of their own whom
        # no id names, or a marital unit shared with a named parent, shows them.
        year = period.this_year
        other_slot_blank = ((first >= 0) & (person("parent_2_id", year) == 0)) | (
            (second >= 0) & (person("parent_1_id", year) == 0)
        )
        other_parent = possible_parent(person, year) & person.tax_unit.any(
            eligible_child & other_slot_blank
        )
        spouse_of_parent = person.marital_unit.any(
            linked_child_count(person, year, eligible_child) > 0
        ) & person.tax_unit.any(eligible_child)
        responsible = (
            head_or_spouse
            & ~eligible_child
            & (
                person.tax_unit.any(
                    eligible_child & (no_resident_parent | parent_files)
                )
                | other_parent
                | spouse_of_parent
            )
        )
        parent = is_parent_of_any(person, period.this_year, eligible_child)
        income = sum_monthly_income(person, period, ["military_retirement_income"])
        return where(responsible | parent, income, 0)
