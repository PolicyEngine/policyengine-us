from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income import (
    ssi_countable_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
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


def _joint_countable_income(person, period, parameters):
    """Use annual cents to add the couple's cash income before dividing by 12."""
    if annual_input(person, period, "ssi_countable_income") is not None or any(
        has_input_for_period(person.simulation, name, period)
        for name in (
            "uncapped_ssi",
            "ssi_countable_income_monthly",
            "ssi_marital_earned_income",
            "ssi_marital_unearned_income",
        )
    ):
        return None

    marital_income = []
    for name in ("ssi_earned_income", "ssi_unearned_income"):
        annual = np.round(person(name, period.this_year).astype(float) * 100)
        total = _ssi_couple_total(person, period.this_year, annual)
        marital_income.append(total / (100 * MONTHS_IN_YEAR))
    return ssi_countable_income(
        person, period, parameters, marital_income=marital_income
    )


class ma_state_supplement(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts State Supplement payment amount"
    definition_period = MONTH
    defined_for = StateCode.MA
    exhaustive_parameter_dependencies = "gov.states.ma.dta.ssp"
    reference = (
        "https://www.mass.gov/doc/chapter-327-state-supplement-program-0/download#page=8",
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

        joint_claim = person("ssi_claim_is_joint", period.this_year)
        near_exhaustion = (
            joint_claim & (maximum_ss > 0) & (np.abs(maximum_ss + uncapped_ssi) < 0.01)
        )
        if near_exhaustion.any():
            couple_computation = person("ssi_couple_computation_applies", period)
            if (near_exhaustion & couple_computation).any():
                countable_income = _joint_countable_income(person, period, parameters)
                if countable_income is not None:
                    reduction = max_(0, countable_income - federal_amount)
                    balance = (_published_rate(maximum_ss) - reduction).round(10)
                    state_supplement = where(
                        near_exhaustion & couple_computation,
                        max_(0, balance),
                        state_supplement,
                    )

        deeming_applies = ~joint_claim & person(
            "is_ssi_spousal_deeming_applies_monthly", period
        )
        if deeming_applies.any():
            # The ineligible spouse uses the claimant's category for the
            # couple rate. The individual computation caps the deemed payment.
            couple_rate = 2 * _ma_state_supplement_rate(person, period, parameters, "2")
            deemed_rate = max_(maximum_ss, couple_rate.astype(maximum_ss.dtype))
            countable_income = person("ssi_countable_income_monthly", period)
            deemed_supplement = _supplement_after_income(
                deemed_rate, federal_amount, federal_amount - countable_income
            )
            individual_fbr = parameters(period).gov.ssa.ssi.amount.individual
            individual_amount = ssi_living_arrangement_amount(
                person, period, parameters, individual_fbr
            ).astype(federal_amount.dtype)
            individual_supplement = _supplement_after_income(
                maximum_ss,
                individual_amount,
                person("uncapped_ssi_without_spousal_deeming", period),
            )
            state_supplement = where(
                deeming_applies,
                min_(deemed_supplement, individual_supplement),
                state_supplement,
            )

        abd = person("is_ssi_aged_blind_disabled", period.this_year)
        meets_resource_test = person("meets_ssi_resource_test", period)
        eligible = abd & meets_resource_test
        couple_supplement = _ssi_couple_total(
            person, period.this_year, state_supplement
        )
        payment = where(
            joint_claim,
            couple_supplement / 2,
            state_supplement * eligible,
        )
        minimum_payment = parameters(period).gov.states.ma.dta.ssp.minimum_payment
        return where(payment > 0, max_(payment, minimum_payment), payment)
