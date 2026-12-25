from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.deductions.shelter.snap_excess_shelter_expense_deduction import (
    excess_shelter_expense_deduction,
)
from policyengine_us.variables.gov.usda.snap.income.deductions.snap_dependent_care_deduction import (
    dependent_care_deduction,
)
from policyengine_us.variables.gov.usda.snap.income.deductions.snap_earned_income_deduction import (
    earned_income_deduction,
)
from policyengine_us.variables.gov.usda.snap.income.deductions.snap_excess_medical_expense_deduction import (
    excess_medical_expense_deduction,
)
from policyengine_us.variables.gov.usda.snap.income.gross.snap_gross_income_helpers import (
    recounted_gross_income,
)
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    keep_cents,
    round_net_income,
    rounds_any_step,
    snap_rounding,
    unless_entered,
)


class snap_net_test_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP net income for the net income test"
    documentation = (
        "Net income compared with the net income limit: income as the state "
        "rounds it, or actual income if that is lower. "
        "Income entered directly is tested as entered."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#c",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        net_income = spm_unit("snap_net_income", period)
        rounding = snap_rounding(spm_unit, period, parameters)
        rounds = rounds_any_step(rounding)
        if not np.any(rounds):
            return net_income
        # 7 USC 2014(c) bars a household whose income exceeds the limit. One
        # whose actual income is at the limit doesn't, though rounding its
        # amounts can add a dollar or two. So work out net income again with
        # its cents, leaving each amount that was entered as it is.
        with_cents = keep_cents(rounding)
        gross = recounted_gross_income(
            spm_unit,
            period,
            parameters,
            spm_unit.members("snap_income_counted_share", period),
            with_cents,
        )

        def stored(variable):
            return spm_unit(variable, period)

        actual = {
            "snap_earned_income_deduction": unless_entered(
                stored("snap_earned_income_deduction"),
                earned_income_deduction(
                    stored("snap_earned_income"), period, parameters, rounding
                ),
                earned_income_deduction(gross.earned, period, parameters, with_cents),
            ),
            "snap_dependent_care_deduction": unless_entered(
                stored("snap_dependent_care_deduction"),
                dependent_care_deduction(spm_unit, period, parameters, rounding),
                dependent_care_deduction(spm_unit, period, parameters, with_cents),
            ),
            "snap_child_support_deduction": unless_entered(
                stored("snap_child_support_deduction"),
                max_(
                    stored("snap_countable_child_support_expense")
                    - stored("snap_child_support_gross_income_deduction"),
                    0,
                ),
                max_(gross.child_support - gross.excluded_child_support, 0),
            ),
            "snap_excess_medical_expense_deduction": unless_entered(
                stored("snap_excess_medical_expense_deduction"),
                excess_medical_expense_deduction(
                    spm_unit, period, parameters, rounding
                ),
                excess_medical_expense_deduction(
                    spm_unit, period, parameters, with_cents
                ),
            ),
        }
        # A reform can change which deductions count.
        shelter = "snap_excess_shelter_expense_deduction"
        allowed = parameters(period).gov.usda.snap.income.deductions.allowed
        others = [name for name in allowed if name != shelter]
        stored_others = sum(stored(name) for name in others)
        actual_others = sum(
            actual[name] if name in actual else stored(name) for name in others
        )
        stored_pre_shelter = stored("snap_net_income_pre_shelter")
        pre_shelter = unless_entered(
            stored_pre_shelter,
            max_(stored("snap_gross_income") - stored_others, 0),
            max_(gross.total - actual_others, 0),
        )
        actual_shelter = unless_entered(
            stored(shelter),
            excess_shelter_expense_deduction(
                spm_unit, period, parameters, stored_pre_shelter, rounding
            ),
            excess_shelter_expense_deduction(
                spm_unit, period, parameters, pre_shelter, with_cents
            ),
        )
        counts_shelter = shelter in allowed
        deductions = unless_entered(
            stored("snap_deductions"),
            stored_others + counts_shelter * stored(shelter),
            actual_others + counts_shelter * actual_shelter,
        )
        actual_net = unless_entered(
            net_income,
            round_net_income(
                max_(stored("snap_gross_income") - stored("snap_deductions"), 0),
                rounding,
            ),
            max_(gross.total - deductions, 0),
        )
        return where(rounds, min_(net_income, actual_net), net_income)
