from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.ssa.oap._precision import cents


def and_cs_payment(person, period, parameters):
    """Calculate the monthly AND-CS payment before the eligibility test."""
    income = person("co_state_supplement_countable_income", period)
    ssi = person("ssi", period)
    total_countable_income = ssi + income
    p = parameters(period).gov.states.co.ssa.state_supplement
    # 9 CCR 2503-5 3.548(B), 3.549(B): the grant is the standard less
    # total countable income, SSI included.
    standard = p.grant_standard
    co = parameters(period).gov.states.co.ssa
    if hasattr(co, "personal_needs_allowance"):
        # 3.548(D), (F), formerly 3.543(G), (I): in a medical facility for the
        # full month the personal needs allowance replaces the standard.
        arrangement = person("ssi_federal_living_arrangement", period)
        in_facility = (
            arrangement == arrangement.possible_values.MEDICAL_TREATMENT_FACILITY
        )
        if p.first_facility_month_protected:
            # The month after admission is the first full month.
            in_facility = in_facility & ~person(
                "medicaid_ltss_is_month_of_institutional_admission",
                period.last_month,
            )
        standard = where(in_facility, co.personal_needs_allowance, standard)
    grant = max_(0, standard - total_countable_income)
    # 3.520.781(A): a client whose total countable income equals or
    # exceeds the grant standard is not eligible. Since 2012 the standard
    # has equaled the SSI benefit standard for an individual, so this
    # also excludes those "receiving the full SSI benefit standard"
    # (3.546). A single client whose 3.549(A) income equals SSI's
    # countable income has SSI plus that income exactly at the standard,
    # so the test is on the grant in cents: single-precision arithmetic
    # must not turn a $0 grant into a positive one.
    eligible = np.round(grant, 2) > 0
    # 3.546(C)(2), (E), 3.549(B): an eligible client's grant below the
    # payment floor standard is raised to it by a state supplementary
    # payment.
    payment = where(eligible, max_(grant, p.payment_floor), 0)
    # 3.548(B)(2), formerly 3.543(B)(2), and 3.581(D): prorate the first month.
    fraction = np.clip(person("co_oap_first_month_fraction", period), 0, 1)
    return where(fraction < 1, cents(payment * fraction), payment)


class co_state_supplement(Variable):
    value_type = float
    entity = Person
    label = "Colorado State Supplement"
    unit = USD
    definition_period = MONTH
    defined_for = "co_state_supplement_eligible"
    reference = (
        # PDF pages 64-65
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=6928#page=64",
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=8577#page=76",
        # PDF pages 64, 91-96, 134
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?fileName=9+CCR+2503-5&ruleVersionId=12428#page=64",
    )

    def formula(person, period, parameters):
        return and_cs_payment(person, period, parameters)
