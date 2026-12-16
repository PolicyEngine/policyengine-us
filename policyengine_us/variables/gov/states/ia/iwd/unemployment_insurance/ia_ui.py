from policyengine_us.model_api import *


class ia_ui(Variable):
    value_type = float
    entity = Person
    label = "Iowa Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ia_ui_monetarily_eligible"
    reference = ("https://www.legis.iowa.gov/docs/code/2026/96.3.pdf",)

    # Not modeled: alternate base periods; second-benefit-year requalification;
    # non-monetary eligibility, disqualifications, and offsets; business-closing
    # benefits; Extended Benefits and training extensions; work sharing; and
    # part-time-worker provisions. Iowa has no waiting week, so none is deducted.
    # Dependents: the model counts the current-year tax unit's dependents, not
    # those on the preceding year's return; it ignores the 10-day window for
    # adding dependents after the initial claim; and it does not enforce the
    # bars on claiming one dependent on two concurrent benefit years or a
    # spouse who lists the claimant as a dependent.
    # Benefit year: the maximum and minimum weekly benefit amounts and the
    # quarter wage minimums change on the first day of the first full week in
    # July; a YEAR period reads the values in effect on 1 January.
    # Parameter values start with benefit years beginning July 2, 2023, so
    # periods before 2024 are not modeled.
    # Microsimulation limitation: quarterly wage, weekly-earnings, and weeks-
    # unemployed inputs default to 0 and are not imputed, so this program is
    # inert in dataset runs unless the household calculator supplies them.

    def formula(person, period, parameters):
        weekly = person("ia_ui_weekly_payable", period)
        weeks = person("weeks_unemployed", period)
        maximum = person("ia_ui_maximum_benefit_amount", period)
        return min_(weekly * weeks, maximum)
