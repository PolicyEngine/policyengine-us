from policyengine_us.model_api import *


class snap_countable_tanf(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "TANF cash countable as SNAP unearned income"
    unit = USD
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(2)(i)",
        "http://services.dpw.state.pa.us/OIMPolicyManuals/OIMArchive/2019-1/CASH/137_Cash_Initiatives/137.4_Work_Expense_Reimbursement.htm",
    )

    def formula(spm_unit, period, parameters):
        year = period.this_year
        simulation = spm_unit.simulation
        if parameters(year).gov.hhs.tanf.abolish_tanf or any(
            has_input_for_period(simulation, variable, year)
            for variable in ("tanf", "tanf_if_takes_up")
        ):
            return spm_unit("tanf", period, options=[DIVIDE])

        in_pa = spm_unit.household("state_code", year) == StateCode.PA
        if not in_pa.any():
            return spm_unit("tanf", period, options=[DIVIDE])

        pa_cash = spm_unit("pa_tanf", period)
        # A supplied amount is cash already. Exclude only modeled reimbursements.
        if not has_input_for_period(simulation, "pa_tanf", period):
            pa_cash = pa_cash - spm_unit("pa_tanf_work_expense_reimbursement", period)
        pa_cash = pa_cash * spm_unit("takes_up_tanf_if_eligible", year)
        if in_pa.all():
            return pa_cash
        return where(in_pa, pa_cash, spm_unit("tanf", period, options=[DIVIDE]))
