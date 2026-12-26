from policyengine_us.model_api import *


class va_ccsp_reimbursable_days(Variable):
    value_type = float
    entity = Person
    label = "Virginia CCSP reimbursable days in the month"
    documentation = (
        "Total payable days, including attendance and any authorized "
        "reimbursable absences or provider closures. Defaults to average monthly "
        "attendance. If anyone enters reimbursable days for a month, everyone "
        "else in the simulation without an entry reads zero days that month."
    )
    definition_period = MONTH
    unit = "days"
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/admincode/title8/agency20/chapter790/section80/",
        # PDF page 85
        "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=85",
    )

    def formula(person, period, parameters):
        return person("childcare_attending_days_per_month", period.this_year)
