from policyengine_us.model_api import *


class refundable_ctc_self_employment_tax(Variable):
    value_type = float
    entity = Person
    label = "Self-employment tax counted by the refundable Child Tax Credit"
    unit = USD
    documentation = (
        "Half of each person's self-employment tax. Section 24(d)(2)(A)(ii) "
        'counts "50 percent of the taxes imposed by section 1401", which is '
        "part of the tax and not the section 164(f) deduction for it, so a "
        "repeal of the deduction leaves this amount unchanged. Additional "
        "Medicare Tax is counted separately, in ctc_social_security_tax."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s24/#d-2-A-ii",
        "https://www.irs.gov/pub/irs-prior/f1040s8--2024.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.credits.ctc.refundable.social_security
        return person("self_employment_tax", period) * p.self_employment_tax_share
