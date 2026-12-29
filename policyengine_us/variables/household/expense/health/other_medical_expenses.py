from policyengine_us.model_api import *


class other_medical_expenses(Variable):
    value_type = float
    entity = Person
    label = "Other medical expenses"
    unit = USD
    definition_period = YEAR
    uprating = "calibration.gov.hhs.cms.moop_per_capita"
    # CPS ASEC medical care question (PMED_VAL), PDF pages 2-3.
    reference = "https://www.census.gov/content/dam/Census/library/working-papers/2015/demo/Medical-Out-of-pocket-Expenses-CPSASEC-2013-2014.pdf#page=2"
    documentation = (
        "Out-of-pocket costs of this person's own medical care other than "
        "insurance premiums and over-the-counter products, such as copays for "
        "doctor and dentist visits, diagnostic tests, prescription medicine, "
        "glasses and contacts, and medical supplies. The CPS ASEC reports "
        "these expenses for the person cared for, including payments by "
        "other household members on that person's behalf. Report the portion "
        "paid by tax-unit dependents separately in "
        "tax_unit_dependent_paid_other_medical_expenses for tax calculations."
    )
