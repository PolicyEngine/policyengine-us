from policyengine_us.model_api import *


class snap_last_certification_date(Variable):
    value_type = date
    entity = SPMUnit
    definition_period = MONTH
    label = "Date of the household's most recent SNAP certification or recertification"
    documentation = (
        "Supply the date of the current certification for each benefit month. "
        "When unavailable, the calculation treats the household as newly "
        "certified at the start of the benefit month."
    )
    reference = "https://fns-prod.azureedge.us/sites/default/files/resource-files/OBBB-LIHEAP-Implementation-Memo.pdf#page=2"

    def formula(spm_unit, period, parameters):
        return np.full(spm_unit.count, period.start.date, dtype="datetime64[D]")
