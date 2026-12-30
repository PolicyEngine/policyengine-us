from policyengine_us.model_api import *


class il_aabd_institutional_resident(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Confirmed resident for the Illinois AABD institutional cash exclusion"
    default_value = False
    calculate_output = calculate_output_add
    defined_for = StateCode.IL
    reference = (
        "https://www.ilga.gov/commission/jcar/admincode/089/089001130B00700R.html"
    )
    documentation = """
    Enter true for each person and month meeting the unit code's residence
    and duration conditions after exceptions. A shared code alone does not
    identify a resident. Confirm public institution residence even in a
    one-person unit, since placement alone does not establish duration.
    Use il_aabd_incarcerated_full_month separately for correctional custody.
    """
