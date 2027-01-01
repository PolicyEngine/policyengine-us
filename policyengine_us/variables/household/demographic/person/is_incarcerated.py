from policyengine_us.model_api import *


class is_incarcerated(Variable):
    value_type = bool
    entity = Person
    label = "Is incarcerated"
    documentation = """
    Whether this person is incarcerated.
    Enter each month in custody, or the whole year. A month without an entry counts as no.
    SSI treats a reported month as full when both adjacent months are also
    reported, or when all twelve months of the calendar year are reported
    and no full month is entered for that year.
    Use ssi_in_public_institution_full_month for known full months. For a
    stay that begins in January and ends in December, enter the full months
    so SSI can pay for partial months. An answer for a single month stands,
    also a false one.
    """
    definition_period = MONTH
    # Count reported months without carrying a true input into later months.
    calculate_output = calculate_output_add
