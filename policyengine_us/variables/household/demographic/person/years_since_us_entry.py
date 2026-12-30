from policyengine_us.model_api import *


class years_since_us_entry(Variable):
    value_type = float
    entity = Person
    label = "Years since US entry or qualified immigration status grant"
    unit = "year"
    definition_period = YEAR
    default_value = 5
    # 8 USC 1613(a) defines the federal five-year limited eligibility
    # period. The default of 5 here is a PolicyEngine modeling decision —
    # not a statutory value — chosen to treat unspecified-entry persons as
    # past the five-year bar, preserving pre-5-year-bar behavior for
    # households that do not supply this input. Refugee-like or bar-exempt
    # statuses are handled via separate parameter lists rather than this
    # clock. SNAP (7 CFR 273.4(a)(6)(iii)) reads this as cumulative years in
    # qualified alien status since the person first obtained it.
    documentation = (
        "Years since the person entered the United States in a qualified "
        "immigration status, or was granted that status here. SSI's "
        "seven-year limit counts from admission as a refugee, or from the "
        "grant of asylum, withholding of deportation or Cuban or Haitian "
        "entrant status (8 USC 1612(a)(2)(A)). So for somebody granted a "
        "status here, enter the years since the grant, not since arrival. For "
        "a permanent resident who had one of these statuses before, count "
        "from that admission or grant, not from the green card."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/8/1613",
        "https://www.law.cornell.edu/uscode/text/8/1612#a_2_A",
    )
