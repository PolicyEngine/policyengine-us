from policyengine_us.model_api import *


class is_incarcerated(Variable):
    value_type = bool
    entity = Person
    label = "Is incarcerated"
    documentation = """
    Whether this person is incarcerated.
    Enter each month in custody, or the whole year. A month without an entry counts as no.
    SSI stops only for full months in custody. It treats all twelve months of
    a calendar year as full when all are reported and no full month is entered
    for that year. In every other case, and for a stay that begins in January
    and ends in December, also enter each full month in
    ssi_in_public_institution_full_month. An answer there for a single month
    stands, also a false one.
    """
    definition_period = MONTH
    # Count reported months without carrying a true input into later months.
    calculate_output = calculate_output_add
