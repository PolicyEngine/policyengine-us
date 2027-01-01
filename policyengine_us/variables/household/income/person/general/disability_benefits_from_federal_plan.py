from policyengine_us.model_api import *


class disability_benefits_from_federal_plan(Variable):
    value_type = float
    entity = Person
    label = "disability benefits from a federal civilian plan"
    unit = USD
    documentation = (
        "The part of disability_benefits that a federal civilian employee plan "
        "pays as disability retirement, for example under FERS or CSRS. "
        "Include this amount in disability_benefits. Leave out temporary "
        "disability pay from a job the person still holds: enter that in "
        "disability_benefits alone. Before minimum retirement age, the "
        "taxable part also goes in "
        "disability_benefits_before_minimum_retirement_age. Leave out military "
        "disability retired pay (disability_benefits_from_military_plan), "
        "Social Security, Railroad Retirement and workers' compensation, "
        "including Federal Employees' Compensation Act payments. Defaults to "
        "zero."
    )
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.employment_income_per_capita"
    reference = "https://www.irs.gov/pub/irs-prior/p721--2024.pdf#page=19"
