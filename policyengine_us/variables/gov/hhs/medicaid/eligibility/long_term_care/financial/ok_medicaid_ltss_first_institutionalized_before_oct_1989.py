from policyengine_us.model_api import *


class ok_medicaid_ltss_first_institutionalized_before_oct_1989(Variable):
    value_type = bool
    entity = Person
    label = (
        "Oklahoma married institutional applicant first institutionalized before "
        "September 30, 1989"
    )
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a married Oklahoma institutional Medicaid applicant's "
        "current continuous period of institutionalization began before "
        "September 30, 1989. Under OAC 317:35-19-21(a)(3)(B)(xi)-(xii) and "
        "42 USC 1396r-5(c), pre-MCCA separate resource ownership rules apply "
        "instead of modern combined spousal impoverishment resource "
        "attribution, so only the applicant's own countable resources are "
        "tested against the $2,000 individual limit (community spouse's "
        "solely owned resources are excluded). Defaults to false each month."
    )
    reference = (
        "https://oklahoma.gov/ohca/policies-and-rules/xpolicy/medical-assistance-for-adults-and-children-eligibility/nursing-facility-services/determining-financial-eligibility-for-care-in-nursing-facility.html",
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#c",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return False
