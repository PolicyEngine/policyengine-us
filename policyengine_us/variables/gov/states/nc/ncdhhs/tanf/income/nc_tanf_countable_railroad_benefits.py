from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    may_be_parent_of_child_in_spm_unit,
)


class nc_tanf_countable_railroad_benefits(Variable):
    value_type = float
    entity = Person
    label = "North Carolina Work First countable railroad retirement benefits"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NC
    reference = (
        # PDF pages 1-2, 15, 18, 48
        "https://policies.ncdhhs.gov/wp-content/uploads/wf-114_1-2-2024.pdf#page=1",
    )

    def formula(person, period, parameters):
        gross = person("railroad_benefits", period)
        withheld = person("railroad_benefits_medicare_premium_withheld", period)
        retroactive = person("railroad_benefits_retroactive_lump_sum", period)
        other_lump_sum = person("railroad_benefits_nonretroactive_lump_sum", period)
        enrolled = person.spm_unit("is_tanf_enrolled", period.first_month)
        excluded_award = where(
            enrolled, max_(retroactive, 0) + max_(other_lump_sum, 0), 0
        )
        countable = max_(gross - max_(withheld, 0) - excluded_award, 0)
        age_limit = parameters(period).gov.states.nc.ncdhhs.tanf.eligibility.age_limit
        child = person("age", period) < age_limit
        parent = may_be_parent_of_child_in_spm_unit(person, period, child)
        # WF-114 section I counts the income of parents, step-parents included,
        # and children, and none of a non-parent caretaker's or their spouse's.
        couple = person("is_tax_unit_head_or_spouse", period)
        step_parent = couple & person.tax_unit.any(couple & parent)
        # Without a child, the income record cannot identify a child-only case.
        included = child | parent | step_parent | ~person.spm_unit.any(child)
        return where(included, countable, 0)
