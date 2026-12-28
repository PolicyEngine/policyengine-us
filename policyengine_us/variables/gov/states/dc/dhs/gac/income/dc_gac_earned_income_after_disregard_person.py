from policyengine_us.model_api import *


class dc_gac_earned_income_after_disregard_person(Variable):
    value_type = float
    entity = Person
    label = "DC General Assistance for Children (GAC) earned income after disregard per person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(e)",
        "https://dcregs.dc.gov/Common/DCMR/RuleDetail.aspx?RuleId=R0055900",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(f)",
    )
    defined_for = "dc_gac_eligible_child"

    def formula_1991_08_17(person, period, parameters):
        p = parameters(period).gov.states.dc.dhs
        wages = person("dc_gac_monthly_wages", period)
        business_income = max_(person("self_employment_income", period), 0) + max_(
            person("sstb_self_employment_income", period), 0
        )
        earnings = wages + business_income

        part_time_student = person("dc_gac_is_part_time_student", period)
        status = person("dc_gac_is_full_time_employed", period)
        # Before the TANF hours requirement, use only a reported job status.
        higher = p.tanf.work_requirement.required_hours.single_parent.higher
        weekly = getattr(higher, "amount", np.inf)
        monthly = weekly * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        hours = person("monthly_hours_worked", period.this_year)
        weekly_hours = person("hours_worked_last_week", period.this_year)
        hours = where(hours > 0, hours, weekly_hours * WEEKS_IN_YEAR / MONTHS_IN_YEAR)
        works_full_time = (status == 1) | ((status == -1) & (hours >= monthly))
        student_deduction = (
            p.gac.income_disregard.amount
            + person("dc_gac_mandatory_payroll_deductions", period)
            + person("dc_gac_cost_of_producing_income", period)
        )
        # Source conflict us-dc:gac-child-gross-earnings
        return where(
            part_time_student & works_full_time,
            max_(earnings - student_deduction, 0),
            0,
        )
