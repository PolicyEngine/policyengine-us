from policyengine_us.model_api import *


class ri_medicaid_ltss_first_institutionalized_before_oct_1989(Variable):
    value_type = bool
    entity = Person
    label = "Rhode Island LTSS applicant first continuously institutionalized before September 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicator that the applicant's first continuous period of "
        "institutionalization began before September 30, 1989. Under 42 USC "
        "1396r-5(c)(1)(A) and 210-RICR-50-00-6 § 6.5.2, spousal "
        "impoverishment CSRA rules do not apply to continuous stays beginning "
        "before September 30, 1989, so the applicant is evaluated solely "
        "against Rhode Island's $4,000 individual resource limit."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#c_1_A",
        "https://rules.sos.ri.gov/regulations/part/210-50-00-6",
    )
