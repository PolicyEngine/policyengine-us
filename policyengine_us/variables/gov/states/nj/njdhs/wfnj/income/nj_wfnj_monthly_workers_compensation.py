from policyengine_us.model_api import *


class nj_wfnj_monthly_workers_compensation(Variable):
    value_type = float
    entity = Person
    label = "New Jersey WFNJ monthly temporary workers' compensation"
    documentation = (
        "Expected temporary workers' compensation for this month in the WFNJ "
        "budget, excluding retroactive awards. The default uses one twelfth "
        "of annual workers' compensation as a steady-payment proxy. Enter zero "
        "for a month without expected compensation when overriding that proxy."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    default_value = -1
    reference = (
        # N.J.A.C. 10:90-3.9(e) and 3.11, PDF pages 99 and 105-106.
        "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=99",
    )

    def formula(person, period, parameters):
        # The missing-value sentinel prevents one month's input carrying forward.
        return -1
