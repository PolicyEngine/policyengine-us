from policyengine_us.model_api import *


class dependent_suspended_rental_loss(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Dependent's rental loss suspended for the year"
    reference = "https://uscode.house.gov/us/usc/t26/s469/"
    documentation = (
        "Enter the positive amount of the net loss in rental_income that "
        "cannot be deducted this year under IRC 469. Leave zero when the "
        "reported loss is already the allowable amount. The model does not "
        "determine passive activity status or carry losses between years."
    )
