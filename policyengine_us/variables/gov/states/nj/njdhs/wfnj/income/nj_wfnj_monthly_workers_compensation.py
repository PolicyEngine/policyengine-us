from policyengine_us.model_api import *


class nj_wfnj_monthly_workers_compensation(Variable):
    value_type = float
    entity = Person
    label = "Temporary workers' compensation for New Jersey WFNJ"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    # PDF pages 96, 99
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=96"
    documentation = """
    Temporary workers' compensation expected in the month. By default, a twelfth
    of the yearly workers_compensation. A retroactive award is a lump sum with
    its own rule (N.J.A.C. 10:90-3.18), which the model doesn't cover, so leave
    it out here.
    """

    def formula(person, period, parameters):
        return max_(person("workers_compensation", period), 0)
