from policyengine_us.model_api import *


class is_ssi_disabled_only_under_section_1619a(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "SSI disabled only under section 1619(a)"
    documentation = (
        "Whether the person is disabled for SSI only because section 1619(a) "
        "keeps a continuing recipient disabled while their earnings exceed the "
        "substantial gainful activity amount, and the person is neither aged "
        "nor blind. States choose whether to supplement this group."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1382h/#a-1",
        "https://www.ecfr.gov/current/title-20/section-416.261",
        "https://secure.ssa.gov/poms.nsf/lnx/0502302010#b",
    )

    def formula(person, period, parameters):
        # is_ssi_disabled is true above SGA only for a section 1619(a)
        # continuing recipient. ssi_engaged_in_sga is always false for blind
        # people, so they are excluded here, and aged people qualify for SSI
        # through age.
        return (
            person("is_ssi_disabled", period)
            & person("ssi_engaged_in_sga", period)
            & ~person("is_ssi_aged", period)
        )
