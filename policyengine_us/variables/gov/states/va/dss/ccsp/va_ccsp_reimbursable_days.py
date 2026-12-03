from policyengine_us.model_api import *


class va_ccsp_reimbursable_days(Variable):
    value_type = int
    entity = Person
    label = "Virginia CCSP reimbursable days in the month"
    documentation = (
        "Total payable days, including attendance and any authorized "
        "reimbursable absences or provider closures."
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
