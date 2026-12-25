from policyengine_us.model_api import *


class medicaid_ltss_reported_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Reported Medicaid LTSS gross monthly unearned income"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Each person's actual monthly unearned income before Medicaid "
        "LTSS income exclusions or qualified income trust deposits. A "
        "nonnegative amount, including zero, replaces the equal monthly "
        "allocation of existing annual gross SSI unearned-income sources. "
        "The default -1 means unspecified and preserves that annual-source "
        "default for this person, including when other people report "
        "actual monthly amounts. Each spouse reports their own income; "
        "the model combines it when couple budgeting applies. In Alaska, "
        "report gross unearned receipts here and report any qualifying "
        "ordinary and necessary expenses of obtaining unearned income "
        "(7 AAC 40.320(a)(7); 20 CFR 416.1123(b)(3)) separately in "
        "ak_medicaid_ltss_unearned_income_collection_expenses."
    )
    reference = "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=6"
