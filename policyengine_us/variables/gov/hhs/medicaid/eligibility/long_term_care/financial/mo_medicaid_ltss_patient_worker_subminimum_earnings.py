from policyengine_us.model_api import *


class mo_medicaid_ltss_patient_worker_subminimum_earnings(Variable):
    value_type = float
    entity = Person
    label = "Missouri Medicaid LTSS subminimum patient-worker institutional earnings"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly earnings received from employment as a patient worker at "
        "subminimum wages in an institution under Fair Labor Standards Act "
        "§ 14(c) and 29 C.F.R. Part 525 (cited as 29 CFR 529 in MO DSS "
        "MHABD Manual § 0815.030.05), excluded from Missouri MHABD vendor "
        "surplus budgeting. Month-scoped (resets to 0 in other months)."
    )
    reference = (
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0815-000-00/0815-030-00/0815-030-05/",
        "https://www.ecfr.gov/current/title-29/subtitle-B/chapter-V/subchapter-A/part-525",
    )

    def formula(person, period, parameters):
        return 0
