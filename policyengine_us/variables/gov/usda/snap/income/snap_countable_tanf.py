from policyengine_us.model_api import *


class snap_countable_tanf(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    label = "TANF cash countable as SNAP unearned income"
    unit = USD
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(2)(i)",
        "http://services.dpw.state.pa.us/OIMPolicyManuals/OIMArchive/2019-1/CASH/137_Cash_Initiatives/137.4_Work_Expense_Reimbursement.htm",
    )

    def formula(spm_unit, period, parameters):
        tanf = spm_unit("tanf", period)
        simulation = spm_unit.simulation
        if parameters(period).gov.hhs.tanf.abolish_tanf or any(
            has_input_for_period(simulation, variable, period)
            for variable in ("tanf", "tanf_if_takes_up")
        ):
            return tanf

        # Deduct only reimbursements included in the modeled annual TANF total.
        reimbursement = sum(
            spm_unit("pa_tanf_work_expense_reimbursement", month)
            for month in period.get_subperiods(MONTH)
            if not has_input_for_period(simulation, "pa_tanf", month)
        )
        return tanf - reimbursement * spm_unit("takes_up_tanf_if_eligible", period)
