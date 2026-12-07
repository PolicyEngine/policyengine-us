from policyengine_us.model_api import *


class mo_medicaid_ltss_court_ordered_spousal_support(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Missouri Medicaid LTSS court-ordered spousal support"
    documentation = (
        "Monthly court-ordered spousal support paid by an institutionalized "
        "Missouri spouse to a community spouse, serving as a floor for the "
        "community spouse allotment under MO DSS MHABD Manual § 0815.030.10.10 "
        "and 42 U.S.C. § 1396r-5(d)(5)."
    )
    reference = (
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0815-000-00/0815-030-00/0815-030-10/0815-030-10-10/",
        "https://www.law.cornell.edu/uscode/text/42/1396r-5",
    )
    default_value = 0

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
