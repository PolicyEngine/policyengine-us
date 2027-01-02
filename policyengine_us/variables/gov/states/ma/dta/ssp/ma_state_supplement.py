from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income import (
    ssi_countable_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_student_exclusion,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._spouse_income_after_support import (
    ineligible_spouse_income_after_support,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
    _ssi_monthly_joint_claim,
    _ssi_separate_budgets,
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.ma.dta.ssp.ma_maximum_state_supplement import (
    _ma_state_supplement_rate,
)


def _supplement_after_income(maximum_ss, federal_amount, uncapped_ssi):
    # Recover the published cents or the half-cent from averaging two rates.
    # Convert the combined standard once, at the precision of SSI income.
    state_rate = _published_rate(maximum_ss)
    combined_standard = (federal_amount + state_rate).astype(federal_amount.dtype)
    exhaustion = combined_standard - federal_amount
    reduction = max_(0, -uncapped_ssi)
    return where(
        (reduction > 0) & (reduction >= exhaustion),
        0,
        max_(0, maximum_ss - reduction),
    )


def _published_rate(rate):
    # A joint share can include half a cent if the spouses use different rates.
    return np.round(rate.astype(float) * 200) / 200


def _near_exhaustion(maximum_ss, uncapped_ssi):
    return (maximum_ss > 0) & (np.abs(maximum_ss + uncapped_ssi) < 0.01)


def _precise_supplement(maximum_ss, federal_amount, countable_income):
    # Recover the published rates before comparing to the float64 income budget.
    federal_rate = federal_amount.astype(float).round(2)
    reduction = max_(0, countable_income - federal_rate)
    return max_(0, (_published_rate(maximum_ss) - reduction).round(10))


def _monthly_cash_income(person, period, name):
    annual = person(name, period.this_year)
    precise = annual.astype(float)
    cents = np.round(precise * 100) / 100
    # Restore cents where the original array represents that cent amount.
    # A distinguishable input with sub-cent precision keeps its full value.
    return where(cents.astype(annual.dtype) == annual, cents, precise) / MONTHS_IN_YEAR


def _precise_spousal_deeming(person, period, parameters, earned, unearned):
    deemed_name = "ssi_income_deemed_from_ineligible_spouse"
    for name in (
        deemed_name,
        "ssi_earned_income_deemed_from_ineligible_spouse",
        "ssi_unearned_income_deemed_from_ineligible_spouse",
    ):
        if annual_input(person, period, name) is not None or has_input_for_period(
            person.simulation, name + "_monthly", period
        ):
            return person(deemed_name + "_monthly", period)

    # The support that the spouse pays and a student spouse's own exclusion
    # come off before the allocations for children, as in SSI's deemed income.
    spouse_unearned, spouse_earned = ineligible_spouse_income_after_support(
        person,
        period,
        unearned=unearned,
        earned=earned,
        support=_monthly_cash_income(person, period, "child_support_expense")
        + _monthly_cash_income(person, period, "alimony_expense"),
    )
    spouse_student_exclusion = ssi_student_exclusion(
        person,
        period,
        parameters,
        lambda month: person("ssi_ineligible_spouse_student_earned_income", month),
        deemor=True,
    )
    spouse_earned = max_(0, spouse_earned - spouse_student_exclusion)
    allocation = person("ssi_spousal_deeming_child_allocations", period)
    # Under 20 CFR 416.1163(b), the allocation uses unearned income first.
    deemed_unearned = max_(0, spouse_unearned - allocation)
    deemed_earned = max_(0, spouse_earned - max_(0, allocation - spouse_unearned))
    # Both budgets exclude the claimant's own student wages.
    earned = max_(
        0,
        earned
        - person("ssi_blind_or_disabled_working_student_exclusion_monthly", period),
    )
    unearned = unearned + person("ssi_in_kind_support_and_maintenance_monthly", period)
    own = _apply_ssi_exclusions_monthly(earned, unearned, parameters, period)
    combined = _apply_ssi_exclusions_monthly(
        earned + deemed_earned, unearned + deemed_unearned, parameters, period
    )
    return max_(0, combined - own)


def _precise_countable_income(person, period, parameters, deeming_applies):
    if annual_input(person, period, "ssi_countable_income") is not None or any(
        has_input_for_period(person.simulation, name, period)
        for name in (
            "uncapped_ssi",
            "ssi_countable_income_monthly",
            "ssi_marital_earned_income",
            "ssi_marital_unearned_income",
            # Annual amounts below don't show an entry for one month.
            "ssi_earned_income",
            "ssi_unearned_income",
            "child_support_expense",
            "alimony_expense",
        )
    ):
        return None, None

    joint = person("ssi_couple_computation_applies", period)
    # SSI takes a spouse's excess business loss off these earnings, except in
    # a month with separate budgets for the two spouses.
    earned = where(
        _ssi_separate_budgets(person, period),
        _monthly_cash_income(person, period, "ssi_earned_income"),
        _monthly_cash_income(person, period, "ssi_earned_income_after_spousal_loss"),
    )
    unearned = _monthly_cash_income(person, period, "ssi_unearned_income")
    spouse = _ssi_spouse_index(person, period.this_year)
    safe_spouse = np.maximum(spouse, 0)
    own = ssi_countable_income(
        person,
        period,
        parameters,
        earned_income=earned + where(joint, earned[safe_spouse], 0),
        unearned_income=unearned
        + where(joint, unearned[safe_spouse], 0)
        - person("ssi_child_support_exclusion", period),
        spousal_deemed=0,
    )
    if not deeming_applies.any():
        return own, own

    deemed = _precise_spousal_deeming(person, period, parameters, earned, unearned)
    return own + where(deeming_applies, deemed, 0), own


class ma_state_supplement(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts State Supplement payment amount"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        # PDF pages 4 and 8: 106 CMR 327.120, 327.320 and 327.330.
        "https://www.mass.gov/doc/chapter-327-state-supplement-program-0/download#page=4",
        "https://www.mass.gov/doc/chapter-327-state-supplement-program-0/download#page=8",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1205.htm",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-2025.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320430",
    )

    def formula(person, period, parameters):
        uncapped_ssi = person("uncapped_ssi", period)
        maximum_ss = person("ma_maximum_state_supplement", period)
        federal_amount = person("ssi_amount_if_eligible", period)
        state_supplement = _supplement_after_income(
            maximum_ss, federal_amount, uncapped_ssi
        )

        joint_claim = _ssi_monthly_joint_claim(person, period)
        federal_deeming = person("is_ssi_spousal_deeming_applies_monthly", period)
        deeming_applies = ~joint_claim & federal_deeming
        near = _near_exhaustion(maximum_ss, uncapped_ssi) & ~federal_deeming
        if deeming_applies.any():
            # The ineligible spouse uses the claimant's category for the
            # couple rate. The individual computation caps the deemed payment.
            couple_rate = 2 * _ma_state_supplement_rate(person, period, parameters, "2")
            deemed_rate = max_(maximum_ss, couple_rate.astype(maximum_ss.dtype))
            deemed_ssi = federal_amount - person("ssi_countable_income_monthly", period)
            individual_fbr = parameters(period).gov.ssa.ssi.amount.individual
            individual_amount = ssi_living_arrangement_amount(
                person, period, parameters, individual_fbr
            ).astype(federal_amount.dtype)
            individual_ssi = person("uncapped_ssi_without_spousal_deeming", period)
            near_deemed = deeming_applies & _near_exhaustion(deemed_rate, deemed_ssi)
            near_individual = deeming_applies & _near_exhaustion(
                maximum_ss, individual_ssi
            )
            near |= near_deemed | near_individual

        precise_income = own_income = None
        if near.any():
            precise_income, own_income = _precise_countable_income(
                person, period, parameters, deeming_applies
            )
            if precise_income is not None:
                state_supplement = where(
                    near & ~deeming_applies,
                    _precise_supplement(maximum_ss, federal_amount, precise_income),
                    state_supplement,
                )

        if deeming_applies.any():
            deemed_supplement = _supplement_after_income(
                deemed_rate, federal_amount, deemed_ssi
            )
            individual_supplement = _supplement_after_income(
                maximum_ss, individual_amount, individual_ssi
            )
            if precise_income is not None:
                deemed_supplement = where(
                    near_deemed,
                    _precise_supplement(deemed_rate, federal_amount, precise_income),
                    deemed_supplement,
                )
                # The federal cap uses a separate individual PMV calculation.
                if not has_input_for_period(
                    person.simulation, "uncapped_ssi_without_spousal_deeming", period
                ):
                    individual_supplement = where(
                        near_individual & ~person("ssi_pmv_applies", period),
                        _precise_supplement(maximum_ss, individual_amount, own_income),
                        individual_supplement,
                    )
            state_supplement = where(
                deeming_applies,
                min_(deemed_supplement, individual_supplement),
                state_supplement,
            )

        abd = person("is_ssi_aged_blind_disabled", period.this_year)
        meets_resource_test = person("meets_ssi_resource_test", period)
        # 106 CMR 327.120 and 327.320 ask both an individual and a couple to
        # meet SSI's resource test. Under 106 CMR 327.120 the SSI application
        # is the application for the supplement. There is no separate one.
        eligible = (
            abd
            & meets_resource_test
            & person("takes_up_ssi_if_eligible", period.this_year)
        )
        couple_supplement = _ssi_couple_total(
            person, period.this_year, state_supplement
        )
        payment = where(joint_claim, couple_supplement / 2, state_supplement) * eligible
        minimum_payment = parameters(period).gov.states.ma.dta.ssp.minimum_payment
        return where(payment > 0, max_(payment, minimum_payment), payment)
