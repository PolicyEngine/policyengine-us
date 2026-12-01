from policyengine_us.model_api import *


class ne_child_care_subsidy_fpg(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Nebraska Child Care Subsidy monthly federal poverty guideline"
    defined_for = StateCode.NE
    reference = (
        "https://dhhs.ne.gov/Guidance%20Docs/Title%20392%20-%20Child%20Care%20Subsidy.pdf#page=6",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=11",
        "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1206",
    )

    def formula(spm_unit, period, parameters):
        p_subsidy = parameters(period).gov.states.ne.dhhs.child_care_subsidy
        current_pregnancies = spm_unit.sum(
            spm_unit.members("current_pregnancies", period.this_year)
        )
        size = spm_unit("spm_unit_size", period.this_year) + where(
            p_subsidy.count_unborn_children, current_pregnancies, 0
        )
        # Nebraska publishes updated subsidy standards each October. Months
        # before October therefore continue to use the prior year's FPG.
        state_group = spm_unit.household("state_group_str", period.this_year)
        year = period.start.year
        if period.start.month >= 10:
            instant_str = f"{year}-10-01"
        else:
            instant_str = f"{year - 1}-10-01"
        p = parameters(instant_str).gov.hhs.fpg
        return (
            p.first_person[state_group] + p.additional_person[state_group] * (size - 1)
        ) / MONTHS_IN_YEAR
