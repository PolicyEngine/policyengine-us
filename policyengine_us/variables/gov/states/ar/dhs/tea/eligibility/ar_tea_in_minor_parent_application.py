from policyengine_us.model_api import *


class ar_tea_in_minor_parent_application(Variable):
    value_type = bool
    entity = Person
    label = "Included in an Arkansas TEA application for a minor parent and child only"
    documentation = (
        "Set this to true for a parent under 18 and for her child when she "
        "applies for the two of them only, and leave it false for everybody else "
        "in the home. Her own parents and siblings then stay out of the "
        "assistance unit, and their income and resources don't count. Without "
        "it, the application covers the whole family. The oldest person entered "
        "is taken as the parent."
    )
    definition_period = MONTH
    defined_for = StateCode.AR
    reference = (
        # 20 CAR § 502-402(f)(1), PDF pages 58-61.
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=58",
        # 20 CAR § 502-510(a)(6).
        "https://codeofarrules.arkansas.gov/Rules/Rule?chapterID=186&levelType=section&partID=792&sectionID=52672&subChapterID=230&subPartID=7993&titleID=20",
    )
