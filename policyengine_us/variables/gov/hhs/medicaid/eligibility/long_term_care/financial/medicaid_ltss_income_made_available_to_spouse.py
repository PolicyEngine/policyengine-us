from policyengine_us.model_api import *


class medicaid_ltss_income_made_available_to_spouse(Variable):
    value_type = float
    entity = Person
    label = (
        "Institutionalized spouse income actually made available to community spouse"
    )
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Monthly income of the institutionalized spouse actually made "
        "available to (or for the benefit of) the community spouse under "
        "42 U.S.C. § 1396r-5(d)(1)(B) (NC DHHS MA-2270 VI.A.7 & VI.B.1, "
        "pp. 12-13; KDHE MKEESM § 8144.2). Under federal law, the Community "
        "Spouse Monthly Income Allowance (CSMA) may be deducted only to the "
        "extent income is actually made available to the community spouse; "
        "in fail-closed states (including NC and KS), leaving this input at "
        "its omitted sentinel (-1) awards $0 CSMA, while supplying any "
        "nonnegative dollar amount (including 0) caps the deducted CSMA at "
        "that made-available amount. Resets to -1 in unspecified months."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396r-5/",
        "https://policies.ncdhhs.gov/wp-content/uploads/MA-2270-LTC-Need-and-Budgeting-ADA-Tested.pdf#page=13",
    )

    def formula(person, period, parameters):
        return -1
