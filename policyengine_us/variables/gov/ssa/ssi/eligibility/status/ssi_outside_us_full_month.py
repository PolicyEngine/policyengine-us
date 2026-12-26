from policyengine_us.model_api import *


class ssi_outside_us_full_month(Variable):
    value_type = bool
    entity = Person
    label = "Outside the United States for the full month for SSI purposes"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1382#f",
        "https://www.ecfr.gov/current/title-20/section-416.1327",
        "https://secure.ssa.gov/poms.nsf/lnx/0500501410",
    )
    documentation = """
    True when the person is outside the United States (the 50 States, the
    District of Columbia and the Northern Mariana Islands) for the full
    calendar month. After an absence of 30 consecutive days, count the person
    as outside the United States until they have been back for 30 consecutive
    days (20 CFR 416.1327(a)(3)). For example, someone who leaves on March 1
    and returns on April 1 is outside for the full months of March and April.
    Leave false for the month in which payments resume partway through, since
    the model does not prorate SSI within a month.
    """
