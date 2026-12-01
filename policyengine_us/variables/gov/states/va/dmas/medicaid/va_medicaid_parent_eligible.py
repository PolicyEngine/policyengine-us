from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.hhs.medicaid.income.deemed.from_ineligible_parent._medicaid_parental_deeming import (
    medicaid_parental_deeming_children,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_any,
)


class va_medicaid_parent_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Virginia Medicaid eligibility for parental deeming"
    definition_period = YEAR
    defined_for = StateCode.VA
    reference = "https://www.dmas.virginia.gov/media/mghpujpo/m05-1-1-26.pdf#page=83"

    def formula(person, period, parameters):
        state = person.household("state_code_str", period)
        children = (state == "VA") & medicaid_parental_deeming_children(
            person, period, state
        )
        parents = is_parent_of_any(person, period, children)
        if not np.any(parents):
            return parents

        supplied = annual_input(person, period, "is_medicaid_eligible")
        if supplied is not None:
            return parents & supplied

        # Determine coverage in the parents' own budgets before applying
        # Virginia's parental deeming to children. Exempt parents in the
        # separate calculation so a child's eligibility cannot feed back
        # into whether that child's parent is eligible.
        simulation = person.simulation
        name = f"{simulation.branch_name}_va_medicaid_parent_coverage_{period}"
        try:
            branch = get_override_branch(
                simulation,
                name,
                period,
                {"va_medicaid_parent_eligible": np.ones_like(parents)},
            )
            return parents & branch.calculate("is_medicaid_eligible", period)
        finally:
            simulation.branches.pop(name, None)
