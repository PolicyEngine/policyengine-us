from policyengine_us.model_api import *


class in_medicaid_ltss_is_institutionalized_from_birth_through_following_month(
    Variable
):
    value_type = bool
    entity = Person
    label = (
        "Indiana infant institutionalized from month of birth through following month"
    )
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when an Indiana infant is institutionalized or hospitalized in "
        "the month of birth and remains institutionalized/hospitalized into "
        "the following calendar month. Under Indiana Medicaid Policy Manual "
        "§ 2635.10.00 (page 67), parental resources are exempt beginning in "
        "the month of birth (rather than the month following admission), so "
        "the child is evaluated under the individual 300% special-income "
        "screen without admission-month parental deeming. Defaults to false "
        "each month."
    )
    reference = (
        "https://www.in.gov/dA/ec2cb4f552/Medicaid_PM_2600.pdf?language_id=1#page=67",
    )

    def formula(person, period, parameters):
        return False
