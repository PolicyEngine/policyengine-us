from policyengine_us.model_api import *


class is_ssi_disabled(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    documentation = "Indicates whether a person is disabled for the Supplemental Security Income program"
    label = "SSI disabled"
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1382c#a_3_A",
        "https://www.law.cornell.edu/uscode/text/42/1382h#a_1",
        "https://www.law.cornell.edu/cfr/text/20/416.261",
        "https://www.law.cornell.edu/cfr/text/20/416.262",
    )

    def formula(person, period, parameters):
        meets_disability_criteria = person("meets_ssi_disability_criteria", period)
        engaged_in_sga = person("ssi_engaged_in_sga", period)
        # The SGA screen is an initial-eligibility test. Under section
        # 1619(a) (42 U.S.C. 1382h(a)(1); 20 CFR 416.261-416.262), a person
        # who was eligible in an earlier month of an unterminated period of
        # eligibility and still has the disabling impairment stays disabled
        # for SSI while earning above SGA. The income, resource and other
        # nondisability tests still apply through the rest of the SSI rules.
        continuing_recipient = person("ssi_section_1619a_continuing_recipient", period)
        return meets_disability_criteria & (~engaged_in_sga | continuing_recipient)
