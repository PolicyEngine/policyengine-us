from policyengine_us.model_api import *
from policyengine_us.tools.tin_inputs import has_taxpayer_number
from policyengine_us.tools.ssn_card_types import has_accepted_ssn_card_type


class meets_ctc_child_identification_requirements(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Child meets CTC identification requirements"
    reference = (
        "https://uscode.house.gov/us/usc/t26/s24/#e-1",
        "https://uscode.house.gov/us/usc/t26/s24/#h-7",
        "https://www.irs.gov/pub/irs-prior/p972--2017.pdf#page=3",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.credits.ctc
        if p.child_ssn_requirement_applies:
            # Section 24(h)(7)(B)(i): a number issued to a US citizen, or to a
            # noncitizen the law allows to work.
            return has_accepted_ssn_card_type(person, period, p.eligible_ssn_card_type)
        return has_taxpayer_number(person, period)
