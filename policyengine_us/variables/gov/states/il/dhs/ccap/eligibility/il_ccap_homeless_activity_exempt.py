from datetime import date

from policyengine_us.model_api import *


class il_ccap_homeless_activity_exempt(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Illinois CCAP temporary activity exemption for homelessness"
    defined_for = StateCode.IL
    reference = "https://www.dhs.state.il.us/page.aspx?item=145161"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.dhs.ccap.eligibility
        homeless = spm_unit("il_ccap_homeless", period)
        if not p.homeless_activity_exemption:
            return spm_unit.filled_array(False)

        approval = spm_unit("il_ccap_homeless_approval_date", period)
        missing = approval == np.datetime64(date.max)
        enrolled = spm_unit("il_ccap_enrolled", period)
        start = np.datetime64(period.start.date)
        # A new determination after a prior homelessness approval requires
        # activity. A new application can supply a fresh approval date.
        determination = spm_unit("il_ccap_determination_date", period)
        renewal = enrolled & (determination <= start) & (determination > approval)
        active = missing & ~enrolled
        if missing.all():
            return homeless & active

        # Use the rules at approval. A later manual revision cannot revive
        # a lapsed approval. Group by month to share parameter lookups.
        month = approval.astype("datetime64[M]")
        service_month = start.astype("datetime64[M]")
        elapsed = (start - approval).astype(int)
        full_months = (service_month - month).astype(int) - (
            approval > month.astype("datetime64[D]")
        )
        for vintage in np.unique(month[month <= service_month]):
            rules = parameters(str(vintage)).gov.states.il.dhs.ccap.eligibility
            if not rules.homeless_activity_exemption:
                continue
            initial = elapsed < rules.homeless_documentation_days
            if rules.homeless_full_months:
                documented = spm_unit("il_ccap_housing_questionnaire_returned", period)
                within_period = (initial | documented) & (
                    full_months < rules.homeless_full_months
                )
            else:
                extension = spm_unit("il_ccap_homeless_extension", period)
                second = elapsed < 2 * rules.homeless_documentation_days
                within_period = initial | (extension & second)
            active = active | ((month == vintage) & within_period)
        return homeless & ~renewal & active
