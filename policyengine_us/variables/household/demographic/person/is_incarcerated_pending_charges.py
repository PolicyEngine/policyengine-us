from policyengine_us.model_api import *


class is_incarcerated_pending_charges(Variable):
    value_type = bool
    entity = Person
    label = "Is incarcerated pending the disposition of charges"
    documentation = (
        "Whether this person's incarceration is detention while charges are "
        "pending, such as awaiting trial. Set it together with "
        "is_incarcerated. 42 U.S.C. 18032(f)(1)(B) lets such a person enroll "
        "through an Exchange."
    )
    definition_period = MONTH
    # Count reported months without carrying a true input into later months.
    calculate_output = calculate_output_add
    reference = (
        "https://uscode.house.gov/us/usc/t42/s18032/#f-1-B",
        "https://www.ecfr.gov/current/title-45/section-155.305#p-155.305(a)(2)",
    )
