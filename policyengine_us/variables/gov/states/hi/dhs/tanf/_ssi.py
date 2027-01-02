from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import has_entry


def receives_ssi(person, period):
    """HAR 17-656.1-17(a) excludes reported and calculated SSI recipients."""
    # An entered payment can leave zeroes for other households (Core #810).
    own = has_entry(person, "ssi", period)
    calculated = person("takes_up_ssi_if_eligible", period.this_year) & (
        person("ssi_if_takes_up", period) > 0
    )
    return (
        person("receives_ssi", period)
        | (own & (person("ssi", period) > 0))
        | (~own & calculated)
    )
