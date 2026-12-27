from policyengine_us.model_api import *


class educational_assistance(Variable):
    value_type = float
    entity = Person
    label = "educational assistance"
    documentation = (
        "Scholarships, grants, and other educational assistance. Enter the "
        "portion of VA education payments that qualifies for the SNAP income "
        "exclusion under 7 CFR 273.9(c)(3), such as assistance for qualifying "
        "tuition or books, here. Enter the portion SNAP counts, such as aid "
        "for ordinary room and board, under veterans_benefits. Identify any "
        "VA cash included here in va_educational_assistance_cash: the "
        "Schedule A sales tax tables and three state credits count it. If "
        "your VA payments are recorded only "
        "here, set is_veteran to true if you have a qualifying service record."
    )
    reference = "https://www.ecfr.gov/current/title-7/subtitle-B/chapter-II/subchapter-C/part-273/subpart-D/section-273.9#p-273.9(c)(3)"
    unit = USD
    definition_period = YEAR
