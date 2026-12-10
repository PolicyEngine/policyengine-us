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
    # pension, pay in lieu of notice (KRS 341.390(2)), workers' compensation,
    # and other offsets; Extended Benefits, approved-training extensions, work
    # sharing, and variable weekly earnings; the KRS 341.385(1)
    # state-average-unemployment-rate schedule (weeks use the agency's
    # published duration); the biennial CPI-U adjustment of the $1,500 minimum
    # base-period wages (KRS 341.350(6); the agency still publishes $1,500).
    # YEAR runs use the maximum weekly benefit amount in force on January 1,
    # so the July 5, 2026 increase to $746 shows from 2027.
    # Microsimulation limitation: the wage inputs default to 0 and are not
    # imputed, so this program is inert in dataset runs.

    def formula(person, period, parameters):
        weekly = person("ky_ui_weekly_payable", period)
        weeks = person("weeks_unemployed", period)
        maximum = person("ky_ui_maximum_benefit_amount", period)
        # KRS 341.380(4) caps the dollar amount, rather than weeks paid.
        # KRS 341.350(2) makes the first week an unpaid waiting week that
        # becomes compensable once the remaining balance on the claim is no
        # more than that week's amount, so only a claim drawn down to the
        # maximum benefit amount receives it. PAM-400 (pages 22 and 49) leaves
        # out that exhaustion rule; the model follows the statute.
        return where(
            weekly * weeks >= maximum,
            maximum,
            weekly * max_(weeks - 1, 0),
        )
