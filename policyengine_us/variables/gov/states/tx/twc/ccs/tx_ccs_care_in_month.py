from policyengine_us.model_api import *


class tx_ccs_care_in_month(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    default_value = True
    label = "Family has a child enrolled in Texas CCS care this month"
    defined_for = StateCode.TX
    reference = (
        "https://www.law.cornell.edu/regulations/texas/40-Tex-Admin-Code-SS-809-93"
    )
    documentation = (
        "Enter false for each month in which none of the family's children "
        "is enrolled in care. A child who stays enrolled but is absent still "
        "counts as being in care. A month without an entry counts as a month "
        "with care. The yearly bill is spread only over months with care."
    )


def ccs_care_months(spm_unit, year):
    """Whether the family has care in each month of the year, or None.

    Each month is read only if it has an entry of its own, because Core
    carries an earlier month's answer forward. Other months have care.
    """
    name = "tx_ccs_care_in_month"
    months = year.get_subperiods(MONTH)
    entered = [has_input_for_period(spm_unit.simulation, name, m) for m in months]
    if not any(entered):
        return None
    return [
        spm_unit(name, m) if e else spm_unit.filled_array(True)
        for m, e in zip(months, entered)
    ]
