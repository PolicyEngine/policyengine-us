from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.deductions.shelter.snap_energy_assistance_helpers import (
    own_entries,
)
from policyengine_us.variables.gov.usda.snap.income.snap_unearned_income import (
    unit_income,
)


class snap_countable_tanf(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "TANF cash countable as SNAP unearned income"
    unit = USD
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(2)(i)",
        "https://dhs.maryland.gov/documents/FIA/Action%20Transmittals-AT%20-%20Information%20Memo-IM/AT-IM2021/21-19%20AT%20-%20Amended%20TCA%20Sanction%20%28HB1313%29.pdf#page=4",
        "https://www.law.cornell.edu/cfr/text/7/273.11",
        "http://services.dpw.state.pa.us/OIMPolicyManuals/OIMArchive/2019-1/CASH/137_Cash_Initiatives/137.4_Work_Expense_Reimbursement.htm",
    )

    def formula(spm_unit, period, parameters):
        year = period.this_year
        simulation = spm_unit.simulation
        if parameters(year).gov.hhs.tanf.abolish_tanf or any(
            has_input_for_period(simulation, variable, year)
            for variable in ("tanf", "tanf_if_takes_up")
        ):
            return unit_income(spm_unit, period, parameters, "tanf")

        in_pa = spm_unit.household("state_code", year) == StateCode.PA
        if not in_pa.all():
            amount = unit_income(spm_unit, period, parameters, "tanf")
            in_md = spm_unit.household("state_code", year) == StateCode.MD
            if in_md.any() and year.start.year >= 2021:
                # SNAP counts Maryland's grant before a child support sanction. A
                # family sanctioned this year counts each month's own grant, so
                # nothing counts once its case is closed (7 CFR 273.11(j)(5)).
                withheld = "md_tca_child_support_withheld_grant"
                sanctioned = add(spm_unit, year, [withheld]) > 0
                # Another family's monthly entry can fill in false or $0.
                # Keep the annual average where the family left that month blank.
                for name in ("is_tanf_enrolled", "md_tca"):
                    entries = own_entries(spm_unit, name, [period])
                    if entries is not None:
                        own = np.array([value is not None for (value,) in entries])
                        sanctioned = sanctioned & own
                own_month = add(spm_unit, period, ["md_tca", withheld])
                own_month = own_month * spm_unit("takes_up_tanf_if_eligible", year)
                amount = where(sanctioned, np.round(own_month, 2), amount)
            if not in_pa.any():
                return amount

        pa_cash = spm_unit("pa_tanf", period)
        # A supplied amount is cash already. Exclude only modeled reimbursements.
        if not has_input_for_period(simulation, "pa_tanf", period):
            pa_cash = pa_cash - spm_unit("pa_tanf_work_expense_reimbursement", period)
        pa_cash = pa_cash * spm_unit("takes_up_tanf_if_eligible", year)
        if in_pa.all():
            return pa_cash
        return where(in_pa, pa_cash, amount)
