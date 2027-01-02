from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ak.dpa.ccap._fics import (
    months_since_certification,
)


class ak_ccap_countable_income_at_certification(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alaska CCAP countable income when the running certification began"
    documentation = (
        "For irregular pay, enter the agency's monthly average in every "
        "month of the certification, including the first, along with "
        "`ak_ccap_certification_start_date`. A positive first-month average "
        "prevents the April through July 2019 hold on a lower contribution. "
        "From August 2019 it also sets the first month's contribution for "
        "a temporary dip. Otherwise the formula returns "
        "zero in the first month or without a date and looks back to the "
        "first month's income in later months. Enter the amount if that "
        "year is missing. Zero counts as known income when the parents "
        "worked or studied that month."
    )
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    unit = USD
    defined_for = StateCode.AK
    reference = (
        "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=288",
        "https://content.govdelivery.com/attachments/AKDHSS/2026/12/01/file_attachments/3878494/FAMILY%20CCAP%20Policies%20and%20Procedures%20Manual%20eff120126.pdf#page=78",
    )

    def formula(spm_unit, period, parameters):
        smi_rate = parameters.gov.states.ak.dpa.ccap.income.smi_rate
        months = months_since_certification(spm_unit, period)
        income = np.zeros(months.shape)
        for elapsed in np.unique(months[months > 0]):
            first_month = period.offset(-int(elapsed), "month")
            # The model has no Alaska amounts before its first percentages.
            if smi_rate(first_month.start) is not None:
                selected = months == elapsed
                countable = spm_unit("ak_ccap_countable_income", first_month)
                income[selected] = countable[selected]
        return income
