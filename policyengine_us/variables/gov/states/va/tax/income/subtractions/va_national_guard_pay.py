from policyengine_us.model_api import *


class va_national_guard_pay(Variable):
    value_type = float
    entity = Person
    label = "Virginia National Guard pay eligible for the Virginia subtraction"
    unit = USD
    documentation = (
        "Wages or salaries for active and inactive service in the National "
        "Guard of the Commonwealth of Virginia, for up to 39 calendar days of "
        "service, received by a member of a rank the law allows (O6 and below "
        "from 2023; O3 and below before), and entered on Schedule ADJ with "
        "subtraction code 28. Excludes pay from the active or reserve "
        "components of the armed forces and from the National Guard of other "
        "states or the District of Columbia. This pay is also part of "
        "employment income."
    )
    definition_period = YEAR
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-322.02/",
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2026-760-instructions.pdf#page=27",
    )
    defined_for = StateCode.VA
    uprating = "calibration.gov.irs.soi.employment_income_per_capita"
