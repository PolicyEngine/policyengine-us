from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._ssi_monthly_spousal_deeming import (
    missing_spouse_schedule,
    payment_spouse_income,
    ssi_spouse_deemed_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_payment_deferred,
)


class dc_ossp(Variable):
    value_type = float
    entity = Person
    label = "DC Optional State Supplemental Payment"
    unit = USD
    definition_period = MONTH
    defined_for = "dc_ossp_eligible"
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.49",
        "https://www.ssa.gov/pubs/EN-05-11162.pdf#page=2",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320430",
        "https://www.law.cornell.edu/cfr/text/20/416.501",
        "https://www.law.cornell.edu/cfr/text/20/416.2015",
    )

    def formula(person, period, parameters):
        # Per POMS SI 02005.001: when federal SSI is payable, the
        # full state supplement applies. When countable income
        # exceeds the FBR, the excess reduces the supplement
        # dollar-for-dollar ("state supplement only" case).
        payment_standard = person("dc_ossp_payment_amount", period)
        uncapped_ssi = person("uncapped_ssi", period)
        income_excess = max_(0, -uncapped_ssi)
        supplement = max_(0, payment_standard - income_excess)
        deeming = person("is_ssi_spousal_deeming_applies_monthly", period)
        # Earlier wages can still reduce a state-only payment after the
        # current month's wages fall below the deeming limit.
        if has_input_for_period(person.simulation, "monthly_employment_income", period):
            deeming = deeming | (
                person("ssi_income_deemed_from_ineligible_spouse_monthly", period) > 0
            )
            deeming &= ~missing_spouse_schedule(person, period, parameters, deeming)
        if deeming.any():
            # SI 01320.430 D uses the full couple rate for the claimant's
            # arrangement, even when the spouse is outside the facility.
            p = parameters(period).gov.states.dc.dhcf.ossp.payment
            arrangement = person("dc_ossp_living_arrangement", period)
            own_balance = person("uncapped_ssi_without_spousal_deeming", period)
            individual = max_(0, payment_standard - max_(0, -own_balance))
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
            couple = max_(0, p.couple[arrangement] - max_(0, income - federal))
            supplement = where(deeming, min_(individual, couple), supplement)
        starts_later = ssi_payment_deferred(person, period, parameters)
        return where(starts_later, 0, supplement)
