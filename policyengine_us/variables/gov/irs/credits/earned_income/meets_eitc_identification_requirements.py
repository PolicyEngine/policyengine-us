from policyengine_us.model_api import *


class meets_eitc_identification_requirements(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Person meets EITC identification requirements"
    reference = (
        # IRC 32(c)(1)(E) specifies filer and spouse needs a taxpayer identification number.
        "https://uscode.house.gov/us/usc/t26/s32/#c-1-E",
        # IRC 32(c)(3)(D)(i) specifies qualifying children need a taxpayer identification number.
        "https://uscode.house.gov/us/usc/t26/s32/#c-3-D-i",
        # IRC 32(m) defines a taxpayer identification number as a SSN,
        # except for those listed in sections II and III of SSA 205(c)(2)(B)(i).
        "https://uscode.house.gov/us/usc/t26/s32/#m",
        # SSA 205(c)(2)(B)(i) defines SSNs used for benefits.
        "https://www.ssa.gov/OP_Home/ssact/title02/0205.htm",
    )

    def formula(person, period, parameters):
        # Section 32(m) takes any number the Social Security Administration
        # issued, unless it was issued under subclause (II) of section
        # 205(c)(2)(B)(i): only so that the person could get a federally funded
        # benefit. That is wider than section 24(h)(7), which the child tax
        # credit, the education credits and the tip, overtime and senior
        # deductions use. A number issued for another reason unrelated to work,
        # such as a state benefit, passes here and fails there. No input says
        # why a number was issued, so this counts only numbers valid for work.
        return person("has_ssn_valid_for_work", period)
