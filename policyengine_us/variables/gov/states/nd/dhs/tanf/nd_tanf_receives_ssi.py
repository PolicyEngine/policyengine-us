from policyengine_us.model_api import *


class nd_tanf_receives_ssi(Variable):
    value_type = bool
    entity = Person
    label = "Left out of the North Dakota TANF household because of SSI"
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        # N.D.A.C. 75-02-01.2-37 and -40, PDF pages 29-31
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=29",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_110_10.htm",
    )

    def formula(person, period, parameters):
        return (person("ssi", period) > 0) | person("receives_ssi", period)
