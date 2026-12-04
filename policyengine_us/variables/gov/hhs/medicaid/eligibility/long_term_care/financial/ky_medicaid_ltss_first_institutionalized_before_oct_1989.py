from policyengine_us.model_api import *


class ky_medicaid_ltss_first_institutionalized_before_oct_1989(Variable):
    value_type = bool
    entity = Person
    label = "Kentucky applicant continuously institutionalized since before September 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicator that a married Kentucky institutional Medicaid applicant's "
        "current continuous period of institutionalization began prior to "
        "September 30, 1989. Under 42 U.S.C. § 1396r-5(c)(1), KY DCBS "
        "Operations Manual Vol. IVA MS 2130 (p. 161), and MS 1770 (p. 86), "
        "MCCA 1988 spousal impoverishment resource-assessment rules apply only "
        "to institutionalization beginning on or after September 30, 1989; for "
        "pre-September 30, 1989 stays, only the institutionalized spouse's own "
        "countable resources (plus any amounts actually contributed by the "
        "community spouse, which callers include in the applicant's countable "
        "resources) are compared against the $2,000 individual limit, and CSRA "
        "is $0. Defaults to False."
    )
    reference = (
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVA.pdf#page=86",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVA.pdf#page=161",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return False
