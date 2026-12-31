from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_is_outside_household import (
    early_budget,
    early_demographics,
)


class nd_tanf_is_left_out_child(Variable):
    value_type = bool
    entity = Person
    label = "Child left out of the North Dakota TANF household by the deprivation rule"
    documentation = (
        "A child who fails the deprivation requirement, in a unit where somebody "
        "else meets it: for example the child of both spouses, when one of them has a "
        "child from before. The needs and income of such a child stay out. If nobody "
        "meets it, the unit isn't eligible. In some homes the child stays in: see "
        "nd_tanf_budgets_stepfamily. An entry says that the child has two able parents "
        "at home and that the other children don't. It doesn't say which of two "
        "spouses is the other children's parent, so enter parent ids or "
        "nd_tanf_is_stepparent too. Make the entry for every month of the year. In one "
        "month alone the child stays out, but a parent's partner can stay in, because "
        "nd_tanf_budgets_stepfamily asks about every month."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        # "their child in common being ineligible (that child's needs will be unmet)"
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_05.htm",
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=15",
    )

    def formula(person, period, parameters):
        if period.start.year < FIRST_MODELED_YEAR:
            budgets = early_budget(person, period, parameters)
            if not np.any(budgets):
                return budgets
            qualifies = early_demographics(person, period, parameters)
        else:
            qualifies = person("is_person_demographic_tanf_eligible", period)
            budgets = person.spm_unit("nd_tanf_budgets_stepfamily", period)
        is_child = qualifies & ~person("nd_tanf_is_caretaker", period)
        meets = person("nd_tanf_meets_deprivation_requirement", period)
        return is_child & ~meets & person.spm_unit.any(qualifies & meets) & budgets
