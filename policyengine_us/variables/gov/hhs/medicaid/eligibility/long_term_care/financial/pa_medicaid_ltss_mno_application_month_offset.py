from policyengine_us.model_api import *


class pa_medicaid_ltss_mno_application_month_offset(Variable):
    value_type = int
    entity = Person
    label = "Pennsylvania Medicaid LTSS MNO application month offset"
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional number of months before the evaluation month that the "
        "Pennsylvania MNO application was filed, used to anchor the "
        "statutory 3-month pre-application medical-expense cutoff under "
        "62 P.S. § 441.3. When -1 (default), anchors the application month "
        "to the MNO budget start month (pa_medicaid_ltss_mno_budget_start_offset) "
        "so reevaluating an ongoing 6-month budget preserves its original "
        "application cutoff; set to 0 for a fresh application requesting a "
        "retroactive budget starting in an earlier month."
    )
    reference = (
        "https://www.legis.state.pa.us/WU01/LI/LI/US/PDF/1967/0/0021..PDF#page=74",
    )

    def formula(person, period, parameters):
        return -1
