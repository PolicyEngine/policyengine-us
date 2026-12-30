from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.ssa.oap._precision import (
    PRECISION,
    cents,
    ssi_paid,
)


class co_oap(Variable):
    value_type = float
    entity = Person
    label = "Colorado Old Age Pension"
    unit = USD
    definition_period = MONTH
    defined_for = "co_oap_eligible_monthly"
    reference = (
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=6928#page=50",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=76",
        "https://olls.info/crs/crs2026-title-26.pdf#page=173",  # § 26-2-114(2)(b)(I)
        # PDF pages 64, 74-77, 134
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=64",
        "https://www.law.cornell.edu/regulations/colorado/9-CCR-2503-5-3.520",
    )

    def formula(person, period, parameters):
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
        # 3.532(D)-(F) limits qualifying facility residents to the PNA
        # in every full calendar month. The first full month deferral
        # in 3.548(F) applies only to AND-CS.
        adult_financial = parameters(period).gov.states.co.ssa
        if hasattr(adult_financial, "personal_needs_allowance"):
            months = person("co_adult_financial_facility_months", period)
            pna = max_(0, adult_financial.personal_needs_allowance - income)
            payment = where(months > 0, pna, payment)
        # 3.532(B)(2), 3.581(D): prorate the monthly award before rounding.
        fraction = person("co_oap_first_month_fraction", period)
        payment = payment * np.clip(fraction, 0, 1)
        # 3.581(E): drop cents unless SSI reduces the grant.
        payment = where(ssi > 0, cents(payment), np.floor(payment + PRECISION))
        # 3.553(C)(2), 3.554(B)(1): advance notice delays a reduction.
        # Preserve the prior award to the cent without delaying increases.
        payment = max_(payment, person("co_oap_grant_under_notice", period))
        # 3.532(E) excludes inmates and residents of unapproved facilities.
        excluded = person("is_incarcerated", period) | person(
            "co_adult_financial_in_unapproved_facility", period
        )
        return where(excluded, 0, payment)
