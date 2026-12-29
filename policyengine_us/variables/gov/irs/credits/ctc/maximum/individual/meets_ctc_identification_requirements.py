from policyengine_us.model_api import *
from policyengine_us.tools.ssn_card_types import has_accepted_ssn_card_type


class meets_ctc_identification_requirements(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Person meets CTC identification requirements"
    reference = (
        "https://uscode.house.gov/us/usc/t26/s24/#h-7",
        "https://www.congress.gov/bill/119th-congress/house-bill/1/text",
    )

    def formula(person, period, parameters):
        # Section 24(h)(7)(B)(i): a number issued to a US citizen, or to a
        # noncitizen the law allows to work.
        p = parameters(period).gov.irs.credits.ctc
        return has_accepted_ssn_card_type(person, period, p.eligible_ssn_card_type)
