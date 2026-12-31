from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.ssa.oap._precision import (
    PRECISION,
    cents,
    ssi_paid,
)


def oap_payment(person, period, parameters):
    """Calculate the monthly pension before the eligibility test."""
    p = parameters(period).gov.states.co.ssa.oap
    # 9 CCR 2503-5 3.532(B), 3.533(B): the grant is the grant standard
    # less total countable income, SSI included (3.533(A)(2)(d)).
    ssi = ssi_paid(person("ssi", period))
    income = ssi + person("co_oap_countable_income", period)
    grant = p.grant_standard - income
    # 3.533 and 3.520.781(A): a client whose total countable income
    # equals or exceeds the grant standard is not eligible.
    # 3.531(D)(2), 3.532(B), 3.533(B): an eligible client's grant below
    # the payment floor standard is raised to it by a state
    # supplementary payment, month by month.
    payment = where(grant > PRECISION, max_(grant, p.payment_floor), 0)
    # 3.532(D), (F): a client in a medical facility for the full month gets at
    # most the personal needs allowance. NOTE: the rule also covers assisted
    # living, group homes and host homes, which no input identifies.
    co = parameters(period).gov.states.co.ssa
    if hasattr(co, "personal_needs_allowance"):
        arrangement = person("ssi_federal_living_arrangement", period)
        in_facility = (
            arrangement == arrangement.possible_values.MEDICAL_TREATMENT_FACILITY
        )
        allowance = max_(0, co.personal_needs_allowance - income)
        payment = where(in_facility, allowance, payment)
    # 3.532(B)(2), 3.581(D): prorate the monthly award before rounding.
    fraction = person("co_oap_first_month_fraction", period)
    payment = payment * np.clip(fraction, 0, 1)
    # 3.581(E): drop cents unless SSI reduces the grant.
    payment = where(ssi > 0, cents(payment), np.floor(payment + PRECISION))
    # 3.553(C)(2), 3.554(B)(1): advance notice delays a reduction.
    # Preserve the prior award to the cent without delaying increases.
    payment = max_(payment, person("co_oap_grant_under_notice", period))
    # 3.532(E): inmates of a penal institution are not eligible. NOTE: neither
    # are residents of an unlicensed private or uncertified public facility,
    # which no input identifies.
    return where(person("is_incarcerated", period), 0, payment)


class co_oap(Variable):
    value_type = float
    entity = Person
    label = "Colorado Old Age Pension"
    unit = USD
    definition_period = MONTH
    defined_for = "co_oap_eligible_monthly"
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=6928#page=50",
        "https://olls.info/crs/crs2026-title-26.pdf#page=173",  # § 26-2-114(2)(b)(I)
        # PDF pages 64, 74-77, 134
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=64",
        "https://www.law.cornell.edu/regulations/colorado/9-CCR-2503-5-3.520",
    )

    def formula(person, period, parameters):
        return oap_payment(person, period, parameters)
