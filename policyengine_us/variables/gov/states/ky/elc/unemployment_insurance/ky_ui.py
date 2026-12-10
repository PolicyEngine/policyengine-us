from policyengine_us.model_api import *


class ky_ui(Variable):
    value_type = float
    entity = Person
    label = "Kentucky Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ky_ui_monetarily_eligible"
    reference = (
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=56868",
        "https://apps.legislature.ky.gov/LAW/STATUTES/statute.aspx?id=53243",
    )

    # Not modeled: the job-injury extended base period; requalification after a
    # prior benefit year; non-monetary eligibility and disqualifications;
    # pension, severance, workers' compensation, and other offsets; Extended
    # Benefits, approved-training extensions, work sharing, and variable weekly
    # earnings. The waiting week is not deducted because KRS 341.350(2) makes it
    # compensable when the remaining claim balance is no more than its amount.
    # Microsimulation limitation: the wage inputs default to 0 and are not
    # imputed, so this program is inert in dataset runs.

    def formula(person, period, parameters):
        weekly = person("ky_ui_weekly_payable", period)
        weeks = person("weeks_unemployed", period)
        maximum = person("ky_ui_maximum_benefit_amount", period)
        # KRS 341.380(4) caps the dollar amount, rather than weeks paid.
        return min_(weekly * weeks, maximum)
