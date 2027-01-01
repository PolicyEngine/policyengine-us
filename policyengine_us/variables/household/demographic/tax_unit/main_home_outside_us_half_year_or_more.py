from policyengine_us.model_api import *


class main_home_outside_us_half_year_or_more(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    default_value = False
    label = "Main home was outside the United States for half the year or more"
    documentation = (
        "Answer yes if your main home, or your spouse's on a joint return, "
        "was outside the 50 states and the District of Columbia for half "
        "the year or more. You then cannot claim the federal earned income "
        "credit, with or without children. Answer no for Guam, the U.S. "
        "Virgin Islands and the Northern Mariana Islands, which pay this "
        "credit through their own income taxes. Answer no for a member of "
        "the armed forces stationed abroad on extended active duty (more "
        "than 90 days or with no fixed end). For Puerto Rico and Palau, "
        "your home address already determines the result."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/32",
        "https://www.law.cornell.edu/uscode/text/26/7530",
    )
