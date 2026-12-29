from policyengine_us.model_api import *


class tipped_employer_is_sstb(Variable):
    value_type = bool
    entity = Person
    label = "Employer that paid the tips is a specified service trade or business"
    definition_period = YEAR
    documentation = (
        "Whether the job that paid the person's tips is with an employer in a "
        "specified service trade or business, such as health care, law, "
        "accounting, consulting, performing arts, athletics or financial "
        "services. 26 USC 224(d)(2)(B) leaves out an employee's tips from such "
        "an employer. If true, tips from the job don't count toward the "
        "federal tip income deduction. Tips from the person's own business "
        "(self_employment_tip_income) still follow the rule for businesses. "
        "On a joint return, true for one spouse identifies the other's "
        "employer as allowed unless both enter true. Otherwise false and "
        "blank leave the employer unknown. "
        "There are two reasons. Few employees have such an employer: at most "
        "about one in seven in the 11 occupations listed in "
        "gov.irs.deductions.tip_income.employee_occupation_groups, by the US "
        "Department of Labor's shares of employees by industry (O*NET). In "
        "some others more do: 65% of food servers outside restaurants work in "
        "health care and social assistance. "
        "And under Notice 2025-69 the IRS accepts these tips in listed "
        "occupations until January 1 of the year after final regulations on "
        "this test. Entering tip_income_deduction_occupation_requirement_met "
        "as true claims that relief and overrides this entry. "
        "With mixed employers, include all tips in tip_income and enter "
        "sstb_employer_tip_income for the excluded portion instead. With an "
        "own business, also enter self_employment_tip_income. Without that "
        "split, tips are assigned to wages first."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/224#d_2_B",
        "https://uscode.house.gov/us/usc/t26/s199A/#d-2",
        "https://www.irs.gov/pub/irs-drop/n-25-69.pdf#page=15",
        "https://www.onetonline.org/link/industry/35-3031.00",
        "https://www.onetonline.org/link/industry/35-3041.00",
    )
