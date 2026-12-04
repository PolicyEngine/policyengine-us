from policyengine_us.model_api import *


class medicaid_ltss_applicant_separate_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS applicant legally separate monthly income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly gross countable income of a married institutional "
        "applicant that is substantiated legally separate income (not "
        "community property) included within the applicant's pre-QIT "
        "gross countable income (before subtracting qualified income "
        "trust deposits). Under IDAPA 16.03.05.764 (Idaho), each spouse "
        "retains their own separate income and only the couple's community "
        "income is split 50/50 under the community-property initial-income "
        "election. Defaults to zero (presuming income acquired during "
        "marriage is community property under IDAPA 16.03.05.764 unless "
        "rebutted)."
    )
    reference = (
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=56",
        "https://healthandwelfare.idaho.gov/services-programs/assisted-care-and-facilities/nursing-home-coverage",
    )

    def formula(person, period, parameters):
        return 0
