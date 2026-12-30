from policyengine_us.model_api import *


class oh_owf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Ohio OWF income eligibility"
    definition_period = MONTH
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-5107.10",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20",
    )

    def formula(spm_unit, period, parameters):
        enrolled = spm_unit("is_tanf_enrolled", period)
        received_recently = spm_unit("oh_owf_received_tanf_recently", period)

        # The initial test compares gross income with 50% of the poverty guideline.
        initial_eligible = spm_unit("oh_owf_initial_income_eligible", period)

        # Ongoing eligibility test: countable income < payment standard
        countable_income = spm_unit("oh_owf_countable_income", period)
        payment_standard = spm_unit("oh_owf_payment_standard", period)
        # Compare whole cents in double precision, because float error at equality
        # could leave a family eligible.
        ongoing_eligible = np.round(countable_income.astype(np.float64), 2) < np.round(
            payment_standard.astype(np.float64), 2
        )

        # Check the date recorded in each earlier month. Another unit may
        # have supplied a new date since this group qualified.
        admitted = spm_unit.filled_array(False)
        for offset in range(1, period.start.month):
            earlier = period.offset(-offset)
            applied = spm_unit("oh_owf_application_date", earlier)
            in_month = applied.astype("datetime64[M]") == np.datetime64(
                earlier.start.date, "M"
            )
            if np.any(in_month):
                admitted |= in_month & spm_unit("oh_owf_eligible", earlier)
        return where(
            enrolled | received_recently | admitted,
            ongoing_eligible,
            initial_eligible & ongoing_eligible,
        )
