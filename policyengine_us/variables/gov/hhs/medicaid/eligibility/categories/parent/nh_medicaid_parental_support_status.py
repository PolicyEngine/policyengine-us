from policyengine_us.model_api import *


class NHMedicaidParentalSupportStatus(Enum):
    NOT_STATED = "Not stated"
    DEPRIVED = "Deprived of parental support or care"
    NOT_DEPRIVED = "Not deprived of parental support or care"


class nh_medicaid_parental_support_status(Variable):
    value_type = Enum
    possible_values = NHMedicaidParentalSupportStatus
    default_value = NHMedicaidParentalSupportStatus.NOT_STATED
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.NH
    label = "New Hampshire Medicaid parental support decision for the child"
    documentation = (
        "Enter the child's documented decision for each month. Death, absence "
        "or incapacity of a parent can also establish deprivation. Leave the "
        "month unstated without a decision, including when one parent is idle "
        "and the other works 100 or more hours. Do not infer a decision from "
        "weekly hours, annual averages or the parents' relative earnings. "
        "Twelve monthly decisions that the child is not deprived count without "
        "a second parent ID if another possible parent lives in the home. They "
        "don't count while another dependent child at home lacks both such "
        "decisions and two parent IDs that name people in the home."
    )
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.4",
        "https://uscode.house.gov/us/usc/t42/s1396u-1/",
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/NH/NH-13-0017-MM1.pdf#page=12",
    )

    # An unanswered period must not inherit a previous decision.
    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
