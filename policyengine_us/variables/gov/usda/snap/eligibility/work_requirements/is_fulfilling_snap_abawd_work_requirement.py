from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_counts_pay_by_month import (
    counted_pay,
)


class is_fulfilling_snap_abawd_work_requirement(Variable):
    value_type = bool
    entity = Person
    label = "Person fulfills the SNAP ABAWD work requirement through hours or workfare"
    definition_period = MONTH
    reference = "https://www.govinfo.gov/content/pkg/CFR-2026-title7-vol4/pdf/CFR-2026-title7-vol4-sec273-24.pdf"

    def formula(person, period, parameters):
        p = parameters(period).gov.usda.snap.work_requirements.abawd
        # Work activity — 7 U.S.C. 2015(o)(2); 7 CFR 273.24(a)(1):
        # (i) work 20 hours per week averaged monthly, which 273.24(a)(1)(i)
        # defines as 80 hours a month, (ii) participate in and comply with a
        # qualifying work program 20+ hours per week, or (iii) any
        # combination. Hours worked are usual weekly hours averaged over all
        # weeks of the year (snap_work_requirement_weekly_hours), since
        # survey data lack monthly work histories; weekly hours convert to a
        # monthly total at 52 / 12 weeks per month.
        weekly_hours_worked = person(
            "snap_work_requirement_weekly_hours", period.this_year
        )
        # In a month with wages that SNAP counts by month, the usual hours were
        # worked, whatever the average over the year.
        pay = counted_pay(person, period, "monthly_employment_income", 0)
        usual_hours = person("weekly_hours_worked_before_lsr", period.this_year)
        weekly_hours_worked = where(pay > 0, usual_hours, weekly_hours_worked)
        work_program_hours = person("weekly_snap_work_program_hours", period.this_year)
        combined_weekly_hours = weekly_hours_worked + work_program_hours
        monthly_hours = combined_weekly_hours * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        meets_hours_threshold = monthly_hours >= p.monthly_hours_threshold
        # (iv) participate in and comply with a workfare program under
        # 7 CFR 273.7(m), which satisfies the requirement regardless of hours.
        is_workfare_participant = person(
            "is_snap_workfare_participant", period.this_year
        )
        is_working = meets_hours_threshold | is_workfare_participant
        return is_working
