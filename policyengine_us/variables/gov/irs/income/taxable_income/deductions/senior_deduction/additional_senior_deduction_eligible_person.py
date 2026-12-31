from policyengine_us.model_api import *
from policyengine_us.tools.ssn_card_types import has_accepted_ssn_card_type


class additional_senior_deduction_eligible_person(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Person is eligible for the additional senior deduction"
    reference = (
        "https://uscode.house.gov/us/usc/t26/s151/#d-5-C",
        "https://www.congress.gov/119/bills/hr1/BILLS-119hr1enr.pdf#page=88",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.deductions.senior_deduction
        # 26 U.S.C. 151(d)(5)(C)(iv) requires the SSN of each qualified
        # individual, as section 24(h)(7) defines an SSN.
        has_ssn = has_accepted_ssn_card_type(person, period, p.eligible_ssn_card_type)
        filing_status = person.tax_unit("filing_status", period)
        not_separate = filing_status != filing_status.possible_values.SEPARATE
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        age = person("age", period)
        p_irs = parameters(period).gov.irs.deductions.standard.aged_or_blind
        aged = age >= p_irs.age_threshold
        return has_ssn & not_separate & head_or_spouse & aged
