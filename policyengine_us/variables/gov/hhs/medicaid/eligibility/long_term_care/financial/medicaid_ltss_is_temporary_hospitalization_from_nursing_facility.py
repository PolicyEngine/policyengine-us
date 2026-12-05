from policyengine_us.model_api import *


class medicaid_ltss_is_temporary_hospitalization_from_nursing_facility(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Medicaid LTSS temporary hospitalization from nursing facility"
    documentation = (
        "Whether an institutionalized nursing facility resident is temporarily "
        "hospitalized during a Medicaid-covered reserve-day / bed-hold "
        "continuation so facility patient-liability budgeting continues rather "
        "than routing to standalone general-hospital spenddown (K.A.R. "
        "129-10-18; KDHE Medical KEESM § 8112.3(3))."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-129-10-18",
        "https://khap.kdhe.ks.gov/KEESM/Oct_2026_Output/8000/8100/8112-3-Institutional-Living-Arrangement.htm",
    )
    default_value = False

    def formula(person, period, parameters):
        return False
