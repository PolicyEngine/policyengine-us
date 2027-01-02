from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._ssi_monthly_spousal_deeming import (
    missing_spouse_schedule,
    payment_spouse_income,
    ssi_spouse_deemed_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_payment_deferred,
)


class de_ssp(Variable):
    value_type = float
    entity = Person
    label = "Delaware State Supplementary Payment"
    unit = USD
    definition_period = MONTH
    defined_for = "de_ssp_eligible"
    reference = (
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415058",
        "https://secure.ssa.gov/poms.nsf/lnx/0501415008PHI",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320430",
        "https://www.law.cornell.edu/cfr/text/20/416.501",
        "https://www.law.cornell.edu/cfr/text/20/416.2015",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.de.dhss.ssp.amount
        joint_claim = person("ssi_claim_is_joint", period.this_year)
        eligible = person("de_ssp_eligible", period)
        is_couple = joint_claim & (
            _ssi_couple_total(person, period.this_year, eligible.astype(int)) == 2
        )
        per_person_amount = where(is_couple, p.couple / 2, p.individual)
        uncapped_ssi = person("uncapped_ssi", period)
        reduction = max_(0, -uncapped_ssi)
        supplement = max_(0, per_person_amount - reduction)
        # SI 01320.430 D compares state awards before applying the federal cap.
        deeming = person("is_ssi_spousal_deeming_applies_monthly", period)
        # A state-only payment can still carry a reduction from spouse wages
        # two months earlier after current wages fall below the deeming limit.
        if has_input_for_period(person.simulation, "monthly_employment_income", period):
            deeming = deeming | (
                person("ssi_income_deemed_from_ineligible_spouse_monthly", period) > 0
            )
            deeming &= ~missing_spouse_schedule(person, period, parameters, deeming)
        if deeming.any():
            own_balance = person("uncapped_ssi_without_spousal_deeming", period)
            individual = max_(0, p.individual - max_(0, -own_balance))
            income = person("ssi_countable_income_monthly", period)
            # SI 02005.005 A.3. Federal eligibility restarts both payments.
            # Only state-only months need a separate budget history.
            if has_input_for_period(
                person.simulation, "monthly_employment_income", period
            ):
                current = ssi_spouse_deemed_income(person, period, parameters)
                state_deemed = payment_spouse_income(
                    person, period, parameters, current, state_rates=True
                )
                income = where(
                    uncapped_ssi < 0,
                    income
                    - person("ssi_income_deemed_from_ineligible_spouse_monthly", period)
                    + state_deemed,
                    income,
                )
            federal = person("ssi_amount_if_eligible", period)
            couple = max_(0, p.couple - max_(0, income - federal))
            supplement = where(deeming, min_(individual, couple), supplement)
        payment = where(
            is_couple,
            _ssi_couple_total(person, period.this_year, supplement) / 2,
            supplement,
        )
        starts_later = ssi_payment_deferred(person, period, parameters)
        return where(starts_later, 0, payment)
