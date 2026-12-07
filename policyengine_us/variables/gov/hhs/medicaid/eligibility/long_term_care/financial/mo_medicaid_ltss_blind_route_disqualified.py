from policyengine_us.model_api import *


class mo_medicaid_ltss_blind_route_disqualified(Variable):
    value_type = bool
    entity = Person
    label = "Missouri Medicaid LTSS blind-only categorical route disqualified"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a Missouri institutional Medicaid LTSS applicant is barred "
        "from Missouri's 209(b) Aid to the Blind categorical route under "
        "Approved SPA MO-23-0030 § D.5 (p. 8) and MO DSS MHABD Manual "
        "§ 0815.005.05 because the applicant either (1) has parents living "
        "in Missouri or a sighted spouse who can provide full support, or "
        "(2) publicly solicits alms. Does not bar eligibility based "
        "independently on age 65+ or disability. Month-scoped (resets to "
        "False in other months)."
    )
    reference = (
        "https://www.medicaid.gov/sites/default/files/2024-01/MO-23-0030.pdf#page=8",
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0815-000-00/0815-005-00/0815-005-05/",
    )

    def formula(person, period, parameters):
        return False
