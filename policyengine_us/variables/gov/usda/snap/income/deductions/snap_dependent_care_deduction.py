from policyengine_us.model_api import *
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    counted_part,
    round_snap_amount,
    snap_rounding,
)
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    get_childcare_bill,
    get_minors_childcare_charge,
)

# State, yearly variable summed by child_care_subsidies, and monthly payment.
MONTHLY_CHILD_CARE_AID = (
    (StateCode.TN, "tn_child_care_subsidies", "tn_ccap"),
    (StateCode.SC, "sc_child_care_subsidies", "sc_ccap"),
)


def dependent_care_deduction(spm_unit, period, parameters, rounding):
    """Monthly dependent care costs that the household pays."""
    # Per 7 CFR 273.9(d)(4), deductible costs cover care of a child
    # under age 18 or an incapacitated person of any age.
    childcare = spm_unit("childcare_expenses", period)
    simulation = spm_unit.simulation
    year = period.this_year
    policy = parameters(year).gov
    if (
        not holds_dataset_inputs(simulation)
        and not policy.abolitions.child_care_subsidies
    ):
        programs = policy.hhs.ccdf.child_care_subsidy_programs
        for state, yearly_aid, monthly_aid in MONTHLY_CHILD_CARE_AID:
            if yearly_aid not in programs:
                continue
            in_state = spm_unit.household("state_code", period) == state
            if not in_state.any():
                continue
            if any(
                simulation._get_recorded_input_array(variable, year) is not None
                for variable in (
                    "childcare_expenses",
                    "child_care_subsidies",
                    yearly_aid,
                )
            ):
                continue
            # Spread the annual bill evenly and deduct the subsidy in the
            # month it pays. Other subsidy amounts keep their usual periods.
            gross = spm_unit.sum(get_minors_childcare_charge(spm_unit.members, period))
            # Beside a family that lists charges by child, the split above is
            # zero. The family's own bill still counts.
            bill = get_childcare_bill(spm_unit, year, minors_only=True)
            gross = where(gross == 0, bill / MONTHS_IN_YEAR, gross)
            # A reform can change the aggregate without changing the state
            # program. Allocate only the aid that the aggregate pays:
            # the state portion follows its monthly schedule and any
            # remaining subsidy is spread evenly.
            annual = max_(spm_unit("child_care_subsidies", year), 0)
            state_annual = min_(max_(spm_unit(yearly_aid, year), 0), annual)
            monthly = spm_unit(monthly_aid, period)
            total = add(spm_unit, year, [monthly_aid])
            # If a reform pays without a monthly schedule, spread it evenly.
            month_share = np.divide(
                monthly,
                total,
                out=np.full_like(monthly, 1 / MONTHS_IN_YEAR),
                where=total != 0,
            )
            other_subsidies = (annual - state_annual) / MONTHS_IN_YEAR
            paid = max_(gross - other_subsidies - state_annual * month_share, 0)
            # Keep South Carolina's yearly average if the entered payments can't
            # be placed. A payment above the level bill shows that the bill isn't
            # level. In a month that only another family entered, the engine
            # stores $0.
            placed = in_state
            if state == StateCode.SC:
                for month in year.get_subperiods(MONTH):
                    if has_input_for_period(simulation, monthly_aid, month):
                        payment = spm_unit(monthly_aid, month)
                        placed = placed & reported(spm_unit, monthly_aid, month)
                        placed = placed & (payment <= gross + 0.01)
            childcare = where(placed, paid, childcare)
    expenses = childcare + spm_unit("care_expenses", period)
    share = spm_unit("snap_expense_counted_share", period)
    counted = counted_part(expenses, share, rounding.amount)
    return round_snap_amount(counted, rounding.amount)


class snap_dependent_care_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP dependent care deduction"
    unit = USD
    documentation = (
        "Deduction from SNAP gross income for dependent care. "
        "Non-modeled provision: 7 CFR 273.9(d)(4) allows these costs "
        "only when necessary for a household member to search for, "
        "accept, or continue employment, comply with SNAP E&T, or "
        "attend training or education preparatory to employment; we "
        "do not track that condition. When only an annual child care bill "
        "is supplied, the model assumes level bills and assigns effective "
        "Tennessee and South Carolina subsidies (up to the effective aggregate "
        "subsidy) to bills in the modeled payment months, or evenly if there "
        "is no schedule. A South Carolina family keeps the yearly average if an "
        "entered payment is above the level monthly bill, apart from rounding to "
        "the cent, or if only another family in the run entered a payment for a "
        "month. "
        "See 7 CFR 273.10(d)(1)–(3) for reimbursement, billing and averaging. "
        "The model divides a supplied annual child care deduction over the year."
    )
    definition_period = MONTH
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title7/html/USCODE-2024-title7-chap51-sec2014.htm",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title7-vol4/pdf/CFR-2025-title7-vol4-sec273-9.pdf#page=11",
        # PDF pages 4-5: disallowed, billed and averaged expenses.
        "https://www.govinfo.gov/content/pkg/CFR-2025-title7-vol4/pdf/CFR-2025-title7-vol4-sec273-10.pdf#page=4",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title7-vol4/xml/CFR-2025-title7-vol4-sec273-11.xml",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)",
    )

    def formula(spm_unit, period, parameters):
        rounding = snap_rounding(spm_unit, period, parameters)
        return dependent_care_deduction(spm_unit, period, parameters, rounding)
