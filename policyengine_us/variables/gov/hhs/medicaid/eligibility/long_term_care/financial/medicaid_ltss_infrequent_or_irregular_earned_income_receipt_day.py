from policyengine_us.model_api import *


class medicaid_ltss_infrequent_or_irregular_earned_income_receipt_day(Variable):
    value_type = int
    entity = Person
    label = "Day of month infrequent or irregular earned income was received"
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Optional calendar day of the month (1-31) when the person received "
        "qualifying infrequent or irregular earned income under 20 CFR "
        "§ 416.1112(c)(2) and SSA POMS SI 00810.410. When both spouses in an "
        "eligible couple have qualifying irregular earned income in the same "
        "month, positive receipt days apply the shared $30 quarterly cap in "
        "chronological order of receipt; 0 (unspecified or same-day receipt) "
        "allocates the shared exclusion to the non-student spouse first."
    )
    reference = (
        "https://www.ecfr.gov/current/title-20/chapter-III/part-416/subpart-K/section-416.1112",
        "https://secure.ssa.gov/poms.nsf/lnx/0500810410",
    )

    def formula(person, period, parameters):
        return 0
