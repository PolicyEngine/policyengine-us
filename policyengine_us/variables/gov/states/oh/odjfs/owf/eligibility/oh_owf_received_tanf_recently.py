from policyengine_us.model_api import *


class oh_owf_received_tanf_recently(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Reapplied within the Ohio Works First reapplication window"
    definition_period = MONTH
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-5107.10",
        "https://codes.ohio.gov/ohio-revised-code/section-1.45",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20",
    )

    def formula(spm_unit, period, parameters):
        applied = spm_unit("oh_owf_application_date", period)
        ceased = spm_unit("oh_owf_cessation_date", period)
        application_month = np.datetime64(period.start.date, "M")
        reapplying = (applied.astype("datetime64[M]") == application_month) & (
            ceased <= applied
        )
        qualifies = spm_unit.filled_array(False)
        for day in np.unique(applied[reapplying]):
            p = parameters(str(day)).gov.states.oh.odjfs.owf.continuing_eligibility
            months = p.reapplication_window_months
            if months == 0:
                continue

            group = reapplying & (applied == day)
            cessation_month = ceased[group].astype("datetime64[M]")
            deadline_month = cessation_month + months
            # Use the same day of the month, or its last day if shorter.
            same_day = deadline_month.astype("datetime64[D]") + (
                ceased[group] - cessation_month
            )
            last_day = (deadline_month + 1).astype("datetime64[D]") - np.timedelta64(
                1, "D"
            )
            qualifies[group] = day <= np.minimum(same_day, last_day)
        return qualifies
