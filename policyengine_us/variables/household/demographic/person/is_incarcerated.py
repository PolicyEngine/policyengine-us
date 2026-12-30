from policyengine_us.model_api import *


class is_incarcerated(Variable):
    value_type = bool
    entity = Person
    label = "Is incarcerated"
    documentation = """
    Whether this person is incarcerated.
    Enter each month in custody, or the whole year. A month without an entry counts as no.
    SSI treats a reported month as full when all twelve months of the
    calendar year are reported or both adjacent months are also reported.
    Use ssi_in_public_institution_full_month for other known full months.
    """
    definition_period = MONTH
    # Count reported months without carrying a true input into later months.
    calculate_output = calculate_output_add
