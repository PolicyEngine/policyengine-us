from policyengine_us.model_api import *


class federal_scholarship_state_credit_deduction_reduction(Variable):
    value_type = float
    entity = Person
    label = "Scholarship state credit reduction of charitable contributions"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Total section 1.170A-1(h)(3) reduction of the donor's cash gifts, "
        "including the nondesignated part of a mixed payment. The default assumes "
        "one fully designated payment or homogeneous fully designated payments "
        "and uses the allowed state credit as the expected maximum. Supply the "
        "sum of receipt-level reductions when designations, credit rates, or "
        "allowed and expected credits differ. Apply the 15-percent exception "
        "to each full payment."
    )
    reference = (
        "https://www.ecfr.gov/current/title-26/section-1.170A-1#p-1.170A-1(h)(3)"
    )

    def formula_2027_01_01(person, period, parameters):
        p = parameters(period).gov.irs.credits.federal_scholarship
        designated = person("federal_scholarship_qualified_contributions", period)
        cash = person("resolved_charitable_cash_donations_50_pct", period)
        qualified = min_(max_(designated, 0), max_(cash, 0))
        state_credit = max_(person("federal_scholarship_state_tax_credit", period), 0)
        exception = qualified * p.state_credit_deduction_exception_rate
        return where(state_credit > exception, min_(state_credit, qualified), 0)
