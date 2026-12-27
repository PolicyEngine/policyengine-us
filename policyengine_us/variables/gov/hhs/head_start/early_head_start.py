from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_or_carry_over
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs
from policyengine_us.variables.gov.hhs.head_start.head_start_qualifying_months import (
    head_start_share_of_year,
)


class early_head_start(Variable):
    value_type = float
    entity = Person
    label = "Early Head Start"
    unit = USD
    definition_period = YEAR
    defined_for = "is_early_head_start_eligible"
    documentation = (
        "State spending per funded slot for an eligible participant, prorated "
        "by qualifying months. Household runs assume take-up if omitted. "
        "A dataset run returns zero when Core cannot use a supplied "
        "takes_up_early_head_start_if_eligible flag, unless "
        "gov.simulation.assume_full_early_head_start_take_up_if_missing is on. "
        "This zero means the model does not estimate Early Head Start for the "
        "dataset. It does not imply zero spending."
    )
    reference = "https://headstart.gov/program-data/article/head-start-program-facts-fiscal-year-2022"

    def formula(person, period, parameters):
        simulation = person.simulation
        flag = "takes_up_early_head_start_if_eligible"
        # Read the flag first so Core tracks the branch's input dependencies.
        # A reform formula takes priority over an earlier year's flag.
        takes_up = person(flag, period)
        gov = parameters(period).gov
        if (
            holds_dataset_inputs(simulation)
            and not gov.simulation.assume_full_early_head_start_take_up_if_missing
            and not has_input_or_carry_over(simulation, flag, period)
        ):
            return 0
        if not takes_up.any():
            return 0

        p = gov.hhs.head_start.early_head_start
        state = person.household("state_code_str", period)
        spending = p.spending[state]
        enrollment = p.enrollment[state]
        mask = enrollment > 0
        result = np.zeros_like(p.spending[state])
        result[mask] = spending[mask] / enrollment[mask]
        # Spending per enrolled child covers a year; a family that qualifies
        # partway through the year gets the share from its first month.
        share = head_start_share_of_year(person, period, "is_early_head_start_eligible")
        return result * takes_up * share
