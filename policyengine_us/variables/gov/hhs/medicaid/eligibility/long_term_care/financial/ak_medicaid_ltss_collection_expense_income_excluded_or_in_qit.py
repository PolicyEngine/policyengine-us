from policyengine_us.model_api import *


class ak_medicaid_ltss_collection_expense_income_excluded_or_in_qit(Variable):
    value_type = float
    entity = Person
    label = "Portion of Alaska collection-expense unearned payment already excluded or in QIT"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional monthly dollar portion of "
        "ak_medicaid_ltss_unearned_income_subject_to_collection_expenses that "
        "is already excluded from countable unearned income in that month "
        "(such as a settlement deposited directly into an Alaska qualifying "
        "income trust under 7 AAC 100.606 or excluded under VA Aid and "
        "Attendance / federal non-income rules). Under 7 AAC 40.320(a)(7), "
        "20 CFR 416.1123(b)(3), and POMS SI 00830.100, collection expenses "
        "can only reduce the countable portion of the related unearned "
        "payment and cannot offset unrelated income such as a pension. When "
        "omitted (-1), any QIT, VA A&A, or federal non-income unearned "
        "exclusions in that month are conservatively treated as overlapping "
        "the related payment first; set 0 when those exclusions come entirely "
        "from unrelated unearned income."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-40.320",
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-100.606",
        "https://www.law.cornell.edu/cfr/text/20/416.1123",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return -1
