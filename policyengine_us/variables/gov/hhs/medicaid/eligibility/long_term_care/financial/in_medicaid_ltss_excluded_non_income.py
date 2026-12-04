from policyengine_us.model_api import *


class in_medicaid_ltss_excluded_non_income(Variable):
    value_type = float
    entity = Person
    label = "Indiana Medicaid LTSS excluded German reparations and reduced VA pension"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly non-income exclusions included in a person's reported "
        "gross monthly unearned income for Indiana's 300% institutional "
        "special income level: qualifying German reparations (Pub. L. "
        "103-286; Indiana Medicaid PM 3400 p. 30) and an already-reduced "
        "$90 VA nursing-facility pension award (38 USC 5503(d); Indiana "
        "Medicaid PM 2800 p. 32). Report only amounts included within "
        "gross unearned income without duplicating VA Aid and Attendance "
        "or Housebound allowances (medicaid_ltss_va_aid_and_attendance_income) "
        "or SSI receipts (medicaid_ltss_ssi_income). Defaults to zero."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/STATUTE-108/pdf/STATUTE-108-Pg1450.pdf#page=1",
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_3400.pdf#page=30",
        "https://www.in.gov/dA/0080ff1385/Medicaid_PM_2800.pdf?language_id=1#page=32",
    )
