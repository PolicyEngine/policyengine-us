from policyengine_us.model_api import *


class MedicaidPrimaryCareStatus(Enum):
    NOT_STATED = "Not stated"
    RESPONSIBLE = "Has primary responsibility"
    NOT_RESPONSIBLE = "Does not have primary responsibility"


class medicaid_primary_care_status(Variable):
    value_type = Enum
    possible_values = MedicaidPrimaryCareStatus
    default_value = MedicaidPrimaryCareStatus.NOT_STATED
    entity = Person
    definition_period = YEAR
    label = "Primary responsibility for a resident dependent child for Medicaid"
    documentation = (
        "Whether a parent has primary responsibility for at least one qualifying "
        "child at home who names them in either parent ID, regardless of who "
        "claims the child. Leave unstated to use the tax role and parent links. "
        "A caretaker's spouse living at home also qualifies."
    )
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.4",
        "https://www.ecfr.gov/current/title-42/section-435.110",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)",
    )

    # An unanswered period must not inherit a previous decision.
    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
